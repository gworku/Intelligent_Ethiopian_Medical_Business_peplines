"""
Database management for Intelligent Ethiopian Medical Business Pipelines.

This module provides database connection management, session handling,
and connection pooling for optimal performance.
"""

import logging
from contextlib import contextmanager
from typing import Generator, Optional
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session, scoped_session
from sqlalchemy.pool import QueuePool
from sqlalchemy.exc import SQLAlchemyError, DisconnectionError
from contextlib import asynccontextmanager
import structlog

from .config import get_settings

# Configure structured logging
logger = structlog.get_logger(__name__)

# Global variables
engine: Optional[Engine] = None
SessionLocal: Optional[sessionmaker] = None
session_factory: Optional[scoped_session] = None


def init_database() -> None:
    """Initialize database connection and session factory."""
    global engine, SessionLocal, session_factory
    
    try:
        settings = get_settings()
        
        # Create database engine with connection pooling
        engine = create_engine(
            settings.database.connection_string,
            poolclass=QueuePool,
            pool_size=settings.database.pool_size,
            max_overflow=settings.database.max_overflow,
            pool_pre_ping=True,
            pool_recycle=3600,  # Recycle connections every hour
            echo=settings.database.echo,
            connect_args={
                "connect_timeout": 10,
                "application_name": "Ethiopian_Medical_Pipelines"
            }
        )
        
        # Create session factory
        SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=engine
        )
        
        # Create scoped session factory for thread safety
        session_factory = scoped_session(SessionLocal)
        
        # Test connection
        with engine.connect() as conn:
            conn.execute("SELECT 1")
        
        logger.info(
            "Database initialized successfully",
            host=settings.database.host,
            database=settings.database.database,
            pool_size=settings.database.pool_size
        )
        
    except Exception as e:
        logger.error("Failed to initialize database", error=str(e))
        raise


def get_db() -> Generator[Session, None, None]:
    """Get database session with automatic cleanup."""
    if not SessionLocal:
        init_database()
    
    db = SessionLocal()
    try:
        yield db
    except Exception as e:
        db.rollback()
        logger.error("Database session error", error=str(e))
        raise
    finally:
        db.close()


@contextmanager
def get_db_context() -> Generator[Session, None, None]:
    """Get database session as a context manager."""
    if not SessionLocal:
        init_database()
    
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error("Database session error", error=str(e))
        raise
    finally:
        db.close()


def get_db_session() -> Session:
    """Get a new database session."""
    if not SessionLocal:
        init_database()
    
    return SessionLocal()


def close_database() -> None:
    """Close database connections and cleanup."""
    global engine, SessionLocal, session_factory
    
    try:
        if session_factory:
            session_factory.remove()
            session_factory = None
        
        if SessionLocal:
            SessionLocal.close_all()
            SessionLocal = None
        
        if engine:
            engine.dispose()
            engine = None
        
        logger.info("Database connections closed successfully")
        
    except Exception as e:
        logger.error("Error closing database connections", error=str(e))


def health_check() -> dict:
    """Check database health and return status."""
    try:
        if not engine:
            return {"status": "not_initialized", "error": "Database not initialized"}
        
        with engine.connect() as conn:
            result = conn.execute("SELECT 1 as health_check")
            row = result.fetchone()
            
            if row and row[0] == 1:
                return {
                    "status": "healthy",
                    "pool_size": engine.pool.size(),
                    "checked_out": engine.pool.checkedout(),
                    "overflow": engine.pool.overflow()
                }
            else:
                return {"status": "unhealthy", "error": "Health check query failed"}
                
    except Exception as e:
        return {"status": "error", "error": str(e)}


def get_connection_info() -> dict:
    """Get database connection information."""
    if not engine:
        return {"status": "not_initialized"}
    
    settings = get_settings()
    return {
        "host": settings.database.host,
        "port": settings.database.port,
        "database": settings.database.database,
        "username": settings.database.username,
        "pool_size": settings.database.pool_size,
        "max_overflow": settings.database.max_overflow,
        "current_pool_size": engine.pool.size() if engine else 0,
        "checked_out_connections": engine.pool.checkedout() if engine else 0
    }


# Database event listeners for better monitoring
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Set SQLite pragmas for better performance."""
    if "sqlite" in str(dbapi_connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA cache_size=10000")
        cursor.execute("PRAGMA temp_store=MEMORY")
        cursor.close()


@event.listens_for(Engine, "checkout")
def receive_checkout(dbapi_connection, connection_record, connection_proxy):
    """Log connection checkout for monitoring."""
    logger.debug("Database connection checked out", connection_id=id(connection_proxy))


@event.listens_for(Engine, "checkin")
def receive_checkin(dbapi_connection, connection_record):
    """Log connection checkin for monitoring."""
    logger.debug("Database connection checked in", connection_id=id(connection_record))


# Async context manager for async operations
@asynccontextmanager
async def get_async_db():
    """Get database session for async operations."""
    db = get_db_session()
    try:
        yield db
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error("Async database session error", error=str(e))
        raise
    finally:
        db.close()


# Database utilities
def execute_raw_sql(sql: str, params: dict = None) -> list:
    """Execute raw SQL query and return results."""
    try:
        with get_db_context() as db:
            result = db.execute(sql, params or {})
            if result.returns_rows:
                return [dict(row) for row in result.fetchall()]
            return []
    except Exception as e:
        logger.error("Raw SQL execution error", sql=sql, error=str(e))
        raise


def bulk_insert(table_name: str, data: list) -> int:
    """Bulk insert data into specified table."""
    try:
        with get_db_context() as db:
            # This is a simplified version - in practice you'd use proper ORM models
            placeholders = ", ".join([f":{i}" for i in range(len(data[0]))])
            sql = f"INSERT INTO {table_name} VALUES ({placeholders})"
            
            result = db.execute(sql, data)
            return result.rowcount
            
    except Exception as e:
        logger.error("Bulk insert error", table=table_name, error=str(e))
        raise


# Initialize database on module import
try:
    init_database()
except Exception as e:
    logger.warning("Database initialization failed on import", error=str(e))
    # This is expected in some environments (e.g., testing)
