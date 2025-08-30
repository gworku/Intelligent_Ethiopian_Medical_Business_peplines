"""
Data Loading Pipeline for Ethiopian Medical Business Analytics Platform

This module provides functionality to load JSON data from the data lake into PostgreSQL,
with support for incremental loading, data validation, and error handling.
"""

import json
import os
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Iterator
from dataclasses import dataclass, asdict
from datetime import datetime
import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.table import Table
import psycopg2
from psycopg2.extras import Json, RealDictCursor
from psycopg2.pool import SimpleConnectionPool
import pandas as pd
from pydantic import BaseModel, Field, validator
import structlog
from sqlalchemy import create_engine, text, MetaData, Table, Column, Integer, String, DateTime, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import hashlib

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)
console = Console()

Base = declarative_base()


class DatabaseConfig(BaseModel):
    """Database configuration model."""
    host: str = Field(default="localhost", description="Database host")
    port: int = Field(default=5432, description="Database port")
    dbname: str = Field(default="kara_medical_db", description="Database name")
    user: str = Field(default="postgres", description="Database user")
    password: str = Field(description="Database password")
    min_connections: int = Field(default=1, description="Minimum connection pool size")
    max_connections: int = Field(default=10, description="Maximum connection pool size")
    schema: str = Field(default="raw", description="Database schema to use")


class LoadingConfig(BaseModel):
    """Data loading configuration model."""
    data_lake_path: Path = Field(description="Path to data lake directory")
    batch_size: int = Field(default=1000, description="Batch size for database inserts")
    validate_json: bool = Field(default=True, description="Validate JSON before loading")
    create_indexes: bool = Field(default=True, description="Create database indexes")
    incremental_loading: bool = Field(default=True, description="Enable incremental loading")
    deduplication: bool = Field(default=True, description="Enable deduplication")


@dataclass
class LoadingStats:
    """Statistics for data loading operations."""
    total_files: int
    processed_files: int
    total_records: int
    inserted_records: int
    skipped_records: int
    error_files: int
    start_time: datetime
    end_time: Optional[datetime] = None
    processing_time: Optional[float] = None


class DataLakeScanner:
    """Scans and discovers JSON files in the data lake."""
    
    def __init__(self, config: LoadingConfig):
        self.config = config
    
    def discover_json_files(self) -> List[Path]:
        """Discover all JSON files in the data lake."""
        json_files = []
        
        if not self.config.data_lake_path.exists():
            logger.warning(f"Data lake path does not exist: {self.config.data_lake_path}")
            return json_files
        
        # Recursively find all JSON files
        for json_file in self.config.data_lake_path.rglob("*.json"):
            if json_file.is_file():
                json_files.append(json_file)
        
        logger.info(f"Discovered {len(json_files)} JSON files in data lake")
        return sorted(json_files)
    
    def get_file_metadata(self, file_path: Path) -> Dict[str, Any]:
        """Extract metadata from file path and content."""
        try:
            # Parse file path to extract channel and date information
            parts = file_path.parts
            channel_name = None
            date_str = None
            
            # Look for date pattern (YYYY-MM-DD) and channel name
            for part in parts:
                if len(part) == 10 and part.count('-') == 2:
                    try:
                        datetime.strptime(part, '%Y-%m-%d')
                        date_str = part
                    except ValueError:
                        continue
                elif part not in ['data', 'raw', 'telegram_messages'] and not part.endswith('.json'):
                    channel_name = part
            
            # Get file stats
            stat = file_path.stat()
            
            return {
                "file_path": str(file_path),
                "file_name": file_path.name,
                "channel_name": channel_name,
                "date": date_str,
                "size_bytes": stat.st_size,
                "modified_time": datetime.fromtimestamp(stat.st_mtime),
                "relative_path": str(file_path.relative_to(self.config.data_lake_path))
            }
        except Exception as e:
            logger.error(f"Error extracting metadata from {file_path}", error=str(e))
            return {"file_path": str(file_path), "error": str(e)}


class DataValidator:
    """Validates JSON data before loading."""
    
    @staticmethod
    def validate_json_structure(data: Any) -> bool:
        """Validate JSON data structure."""
        if not isinstance(data, (dict, list)):
            return False
        
        if isinstance(data, list):
            return all(isinstance(item, dict) for item in data)
        
        return True
    
    @staticmethod
    def validate_message_structure(message: Dict[str, Any]) -> bool:
        """Validate individual message structure."""
        required_fields = ['message_id', 'date', 'text']
        return all(field in message for field in required_fields)
    
    @staticmethod
    def clean_message_data(message: Dict[str, Any]) -> Dict[str, Any]:
        """Clean and normalize message data."""
        cleaned = {}
        
        # Standardize field names
        field_mapping = {
            'message_id': 'message_id',
            'id': 'message_id',
            'date': 'date',
            'text': 'text',
            'message_text': 'text',
            'sender_id': 'sender_id',
            'views': 'views',
            'forwards': 'forwards',
            'media': 'media_path',
            'media_path': 'media_path',
            'channel_name': 'channel_name'
        }
        
        for old_key, new_key in field_mapping.items():
            if old_key in message:
                cleaned[new_key] = message[old_key]
        
        # Ensure required fields have default values
        cleaned.setdefault('message_id', 0)
        cleaned.setdefault('date', datetime.now().isoformat())
        cleaned.setdefault('text', '')
        cleaned.setdefault('views', 0)
        cleaned.setdefault('forwards', 0)
        
        return cleaned


class DatabaseManager:
    """Manages database connections and operations."""
    
    def __init__(self, config: DatabaseConfig):
        self.config = config
        self.pool: Optional[SimpleConnectionPool] = None
        self.engine = None
        self.SessionLocal = None
        self._setup_connections()
    
    def _setup_connections(self) -> None:
        """Initialize database connections."""
        try:
            # Setup connection pool
            self.pool = SimpleConnectionPool(
                self.config.min_connections,
                self.config.max_connections,
                host=self.config.host,
                port=self.config.port,
                dbname=self.config.dbname,
                user=self.config.user,
                password=self.config.password
            )
            
            # Setup SQLAlchemy engine
            connection_string = f"postgresql://{self.config.user}:{self.config.password}@{self.config.host}:{self.config.port}/{self.config.dbname}"
            self.engine = create_engine(connection_string, pool_pre_ping=True)
            self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
            
            logger.info("Database connections initialized successfully")
            
        except Exception as e:
            logger.error("Failed to initialize database connections", error=str(e))
            raise
    
    def create_schema_and_tables(self) -> None:
        """Create database schema and tables."""
        conn = self.get_connection()
        try:
            with conn.cursor() as cur:
                # Create schema
                cur.execute(f"CREATE SCHEMA IF NOT EXISTS {self.config.schema}")
                
                # Create raw messages table
                cur.execute(f"""
                    CREATE TABLE IF NOT EXISTS {self.config.schema}.telegram_messages (
                        id SERIAL PRIMARY KEY,
                        message_id BIGINT,
                        date TIMESTAMP,
                        text TEXT,
                        sender_id BIGINT,
                        views INTEGER DEFAULT 0,
                        forwards INTEGER DEFAULT 0,
                        media_path TEXT,
                        channel_name VARCHAR(255),
                        file_name VARCHAR(255),
                        json_data JSONB,
                        file_hash VARCHAR(64),
                        loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                # Create indexes for better performance
                cur.execute(f"""
                    CREATE INDEX IF NOT EXISTS idx_{self.config.schema}_messages_channel 
                    ON {self.config.schema}.telegram_messages(channel_name);
                    
                    CREATE INDEX IF NOT EXISTS idx_{self.config.schema}_messages_date 
                    ON {self.config.schema}.telegram_messages(date);
                    
                    CREATE INDEX IF NOT EXISTS idx_{self.config.schema}_messages_file_hash 
                    ON {self.config.schema}.telegram_messages(file_hash);
                    
                    CREATE INDEX IF NOT EXISTS idx_{self.config.schema}_messages_json 
                    ON {self.config.schema}.telegram_messages USING GIN (json_data);
                """)
                
                conn.commit()
                logger.info("Database schema and tables created successfully")
                
        except Exception as e:
            conn.rollback()
            logger.error("Error creating database schema and tables", error=str(e))
            raise
        finally:
            self.return_connection(conn)
    
    def get_connection(self):
        """Get a connection from the pool."""
        return self.pool.getconn()
    
    def return_connection(self, conn):
        """Return a connection to the pool."""
        self.pool.putconn(conn)
    
    def file_already_loaded(self, file_hash: str) -> bool:
        """Check if a file has already been loaded."""
        conn = self.get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute(f"""
                    SELECT COUNT(*) FROM {self.config.schema}.telegram_messages 
                    WHERE file_hash = %s
                """, (file_hash,))
                count = cur.fetchone()[0]
                return count > 0
        except Exception as e:
            logger.error("Error checking if file already loaded", error=str(e))
            return False
        finally:
            self.return_connection(conn)
    
    def insert_messages_batch(self, messages: List[Dict[str, Any]], file_metadata: Dict[str, Any]) -> int:
        """Insert a batch of messages into the database."""
        if not messages:
            return 0
        
        conn = self.get_connection()
        try:
            with conn.cursor() as cur:
                for message in messages:
                    cur.execute(f"""
                        INSERT INTO {self.config.schema}.telegram_messages 
                        (message_id, date, text, sender_id, views, forwards, media_path, 
                         channel_name, file_name, json_data, file_hash)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        message.get('message_id'),
                        message.get('date'),
                        message.get('text'),
                        message.get('sender_id'),
                        message.get('views'),
                        message.get('forwards'),
                        message.get('media_path'),
                        file_metadata.get('channel_name'),
                        file_metadata.get('file_name'),
                        Json(message),
                        file_metadata.get('file_hash')
                    ))
                
                conn.commit()
                return len(messages)
                
        except Exception as e:
            conn.rollback()
            logger.error("Error inserting messages batch", error=str(e))
            raise
        finally:
            self.return_connection(conn)
    
    def get_loading_statistics(self) -> Dict[str, Any]:
        """Get statistics about loaded data."""
        conn = self.get_connection()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Total records
                cur.execute(f"SELECT COUNT(*) as total_records FROM {self.config.schema}.telegram_messages")
                total_records = cur.fetchone()['total_records']
                
                # Records by channel
                cur.execute(f"""
                    SELECT channel_name, COUNT(*) as count 
                    FROM {self.config.schema}.telegram_messages 
                    GROUP BY channel_name 
                    ORDER BY count DESC
                """)
                channel_stats = cur.fetchall()
                
                # Records by date
                cur.execute(f"""
                    SELECT DATE(date) as load_date, COUNT(*) as count 
                    FROM {self.config.schema}.telegram_messages 
                    GROUP BY DATE(date) 
                    ORDER BY load_date DESC
                """)
                date_stats = cur.fetchall()
                
                return {
                    "total_records": total_records,
                    "channel_stats": [dict(row) for row in channel_stats],
                    "date_stats": [dict(row) for row in date_stats]
                }
                
        except Exception as e:
            logger.error("Error getting loading statistics", error=str(e))
            return {}
        finally:
            self.return_connection(conn)
    
    def close(self) -> None:
        """Close database connections."""
        if self.pool:
            self.pool.closeall()
        if self.engine:
            self.engine.dispose()
        logger.info("Database connections closed")


class DataLoader:
    """Main data loading pipeline."""
    
    def __init__(self, db_config: DatabaseConfig, loading_config: LoadingConfig):
        self.db_manager = DatabaseManager(db_config)
        self.scanner = DataLakeScanner(loading_config)
        self.validator = DataValidator()
        self.config = loading_config
    
    def load_data(self) -> LoadingStats:
        """Main data loading process."""
        stats = LoadingStats(
            total_files=0,
            processed_files=0,
            total_records=0,
            inserted_records=0,
            skipped_records=0,
            error_files=0,
            start_time=datetime.now()
        )
        
        try:
            # Create database schema and tables
            self.db_manager.create_schema_and_tables()
            
            # Discover JSON files
            json_files = self.scanner.discover_json_files()
            stats.total_files = len(json_files)
            
            if not json_files:
                logger.warning("No JSON files found to process")
                return stats
            
            # Process files with progress bar
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
                console=console
            ) as progress:
                task = progress.add_task("Loading data files...", total=len(json_files))
                
                for json_file in json_files:
                    progress.update(task, description=f"Processing {json_file.name}")
                    
                    try:
                        file_stats = self._process_file(json_file)
                        stats.total_records += file_stats.get('total_records', 0)
                        stats.inserted_records += file_stats.get('inserted_records', 0)
                        stats.skipped_records += file_stats.get('skipped_records', 0)
                        stats.processed_files += 1
                        
                    except Exception as e:
                        logger.error(f"Error processing file {json_file}", error=str(e))
                        stats.error_files += 1
                    
                    progress.advance(task)
            
            # Get final statistics
            db_stats = self.db_manager.get_loading_statistics()
            logger.info("Data loading completed", stats=db_stats)
            
        except Exception as e:
            logger.error("Fatal error in data loading", error=str(e))
            stats.error_files = stats.total_files
        
        finally:
            stats.end_time = datetime.now()
            stats.processing_time = (stats.end_time - stats.start_time).total_seconds()
            self.db_manager.close()
        
        return stats
    
    def _process_file(self, json_file: Path) -> Dict[str, int]:
        """Process a single JSON file."""
        file_stats = {
            'total_records': 0,
            'inserted_records': 0,
            'skipped_records': 0
        }
        
        try:
            # Get file metadata
            file_metadata = self.scanner.get_file_metadata(json_file)
            
            # Calculate file hash for deduplication
            file_hash = self._calculate_file_hash(json_file)
            file_metadata['file_hash'] = file_hash
            
            # Check if file already loaded (incremental loading)
            if self.config.incremental_loading and self.db_manager.file_already_loaded(file_hash):
                logger.info(f"File already loaded, skipping: {json_file.name}")
                return file_stats
            
            # Read and parse JSON
            with open(json_file, 'r', encoding='utf-8') as f:
                json_data = json.load(f)
            
            # Validate JSON structure
            if self.config.validate_json and not self.validator.validate_json_structure(json_data):
                logger.warning(f"Invalid JSON structure in {json_file.name}")
                return file_stats
            
            # Process messages
            messages = []
            if isinstance(json_data, list):
                messages = json_data
            else:
                messages = [json_data]
            
            file_stats['total_records'] = len(messages)
            
            # Clean and validate messages
            valid_messages = []
            for message in messages:
                if isinstance(message, dict):
                    if self.config.validate_json and not self.validator.validate_message_structure(message):
                        file_stats['skipped_records'] += 1
                        continue
                    
                    cleaned_message = self.validator.clean_message_data(message)
                    valid_messages.append(cleaned_message)
                else:
                    file_stats['skipped_records'] += 1
            
            # Insert valid messages in batches
            if valid_messages:
                for i in range(0, len(valid_messages), self.config.batch_size):
                    batch = valid_messages[i:i + self.config.batch_size]
                    inserted = self.db_manager.insert_messages_batch(batch, file_metadata)
                    file_stats['inserted_records'] += inserted
            
            logger.info(f"Processed file {json_file.name}", stats=file_stats)
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error in {json_file.name}", error=str(e))
        except Exception as e:
            logger.error(f"Error processing file {json_file.name}", error=str(e))
            raise
        
        return file_stats
    
    def _calculate_file_hash(self, file_path: Path) -> str:
        """Calculate SHA-256 hash of file content."""
        hash_sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_sha256.update(chunk)
        return hash_sha256.hexdigest()


def display_loading_results(stats: LoadingStats) -> None:
    """Display loading results in a formatted table."""
    results_table = Table(title="Data Loading Results")
    results_table.add_column("Metric", style="cyan")
    results_table.add_column("Value", style="green")
    
    results_table.add_row("Total Files", str(stats.total_files))
    results_table.add_row("Processed Files", str(stats.processed_files))
    results_table.add_row("Total Records", str(stats.total_records))
    results_table.add_row("Inserted Records", str(stats.inserted_records))
    results_table.add_row("Skipped Records", str(stats.skipped_records))
    results_table.add_row("Error Files", str(stats.error_files))
    
    if stats.processing_time:
        results_table.add_row("Processing Time", f"{stats.processing_time:.2f} seconds")
    
    console.print(results_table)


@click.command()
@click.option('--data-lake-path', '-d', required=True, help='Path to data lake directory')
@click.option('--db-host', default='localhost', help='Database host')
@click.option('--db-port', default=5432, help='Database port')
@click.option('--db-name', default='kara_medical_db', help='Database name')
@click.option('--db-user', default='postgres', help='Database user')
@click.option('--db-password', required=True, help='Database password')
@click.option('--batch-size', default=1000, help='Batch size for database inserts')
@click.option('--no-validation', is_flag=True, help='Skip JSON validation')
@click.option('--no-incremental', is_flag=True, help='Disable incremental loading')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
def main(data_lake_path: str, db_host: str, db_port: int, db_name: str, db_user: str, 
          db_password: str, batch_size: int, no_validation: bool, no_incremental: bool, verbose: bool):
    """Main CLI entry point for data loading."""
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    try:
        # Create configurations
        db_config = DatabaseConfig(
            host=db_host,
            port=db_port,
            dbname=db_name,
            user=db_user,
            password=db_password
        )
        
        loading_config = LoadingConfig(
            data_lake_path=Path(data_lake_path),
            batch_size=batch_size,
            validate_json=not no_validation,
            incremental_loading=not no_incremental
        )
        
        # Create and run data loader
        loader = DataLoader(db_config, loading_config)
        
        console.print(f"[green]Starting data loading from {data_lake_path}...[/green]")
        
        stats = loader.load_data()
        
        # Display results
        display_loading_results(stats)
        
    except Exception as e:
        console.print(f"[red]Fatal error: {str(e)}[/red]")
        logger.error("Fatal error in main", error=str(e))


if __name__ == "__main__":
    main()