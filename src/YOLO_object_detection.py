"""
YOLO Object Detection for Ethiopian Medical Business Analytics Platform

This module provides computer vision capabilities to detect and classify objects
in medical product images using YOLOv8, with database integration and batch processing.
"""

import os
import glob
import logging
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime
import asyncio
from concurrent.futures import ThreadPoolExecutor
import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.table import Table
import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import SimpleConnectionPool
import pandas as pd
from ultralytics import YOLO
import cv2
from PIL import Image
import numpy as np
import structlog
from pydantic import BaseModel, Field
import yaml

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


class DatabaseConfig(BaseModel):
    """Database configuration model."""
    host: str = Field(default="localhost", description="Database host")
    port: int = Field(default=5432, description="Database port")
    dbname: str = Field(default="kara_medical_db", description="Database name")
    user: str = Field(default="postgres", description="Database user")
    password: str = Field(description="Database password")
    min_connections: int = Field(default=1, description="Minimum connection pool size")
    max_connections: int = Field(default=10, description="Maximum connection pool size")


class DetectionConfig(BaseModel):
    """Object detection configuration model."""
    model_path: str = Field(default="yolov8n.pt", description="YOLO model path")
    confidence_threshold: float = Field(default=0.5, description="Minimum confidence score")
    iou_threshold: float = Field(default=0.45, description="IoU threshold for NMS")
    max_detections: int = Field(default=100, description="Maximum detections per image")
    image_formats: List[str] = Field(default=[".jpg", ".jpeg", ".png", ".bmp"], description="Supported image formats")
    batch_size: int = Field(default=16, description="Batch size for processing")
    device: str = Field(default="auto", description="Device to use (cpu, cuda, auto)")


@dataclass
class DetectionResult:
    """Structured detection result."""
    image_path: str
    detected_object_class: str
    confidence_score: float
    bounding_box: Tuple[float, float, float, float]
    detection_id: Optional[int] = None
    processed_at: Optional[datetime] = None


class DatabaseManager:
    """Manages database connections and operations."""
    
    def __init__(self, config: DatabaseConfig):
        self.config = config
        self.pool: Optional[SimpleConnectionPool] = None
        self._setup_connection_pool()
    
    def _setup_connection_pool(self) -> None:
        """Initialize connection pool."""
        try:
            self.pool = SimpleConnectionPool(
                self.config.min_connections,
                self.config.max_connections,
                host=self.config.host,
                port=self.config.port,
                dbname=self.config.config.dbname,
                user=self.config.user,
                password=self.config.password
            )
            logger.info("Database connection pool initialized")
        except Exception as e:
            logger.error("Failed to initialize database connection pool", error=str(e))
            raise
    
    def get_connection(self):
        """Get a connection from the pool."""
        return self.pool.getconn()
    
    def return_connection(self, conn):
        """Return a connection to the pool."""
        self.pool.putconn(conn)
    
    def create_tables(self) -> None:
        """Create necessary database tables and schemas."""
        conn = self.get_connection()
        try:
            with conn.cursor() as cur:
                # Create analytics schema
                cur.execute("""
                    CREATE SCHEMA IF NOT EXISTS analytics;
                """)
                
                # Create image detections table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS analytics.fct_image_detections (
                        detection_id SERIAL PRIMARY KEY,
                        image_path TEXT NOT NULL,
                        detected_object_class TEXT NOT NULL,
                        confidence_score FLOAT NOT NULL,
                        bounding_box_x1 FLOAT,
                        bounding_box_y1 FLOAT,
                        bounding_box_x2 FLOAT,
                        bounding_box_y2 FLOAT,
                        detection_metadata JSONB,
                        processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                
                # Create indexes for better performance
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_detections_image_path 
                    ON analytics.fct_image_detections(image_path);
                    
                    CREATE INDEX IF NOT EXISTS idx_detections_object_class 
                    ON analytics.fct_image_detections(detected_object_class);
                    
                    CREATE INDEX IF NOT EXISTS idx_detections_confidence 
                    ON analytics.fct_image_detections(confidence_score);
                """)
                
                conn.commit()
                logger.info("Database tables and indexes created successfully")
                
        except Exception as e:
            conn.rollback()
            logger.error("Error creating database tables", error=str(e))
            raise
        finally:
            self.return_connection(conn)
    
    def insert_detections(self, detections: List[DetectionResult]) -> None:
        """Insert detection results into database."""
        if not detections:
            return
        
        conn = self.get_connection()
        try:
            with conn.cursor() as cur:
                for detection in detections:
                    cur.execute("""
                        INSERT INTO analytics.fct_image_detections 
                        (image_path, detected_object_class, confidence_score, 
                         bounding_box_x1, bounding_box_y1, bounding_box_x2, bounding_box_y2,
                         detection_metadata)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        detection.image_path,
                        detection.detected_object_class,
                        detection.confidence_score,
                        detection.bounding_box[0],
                        detection.bounding_box[1],
                        detection.bounding_box[2],
                        detection.bounding_box[3],
                        self._create_metadata_json(detection)
                    ))
                
                conn.commit()
                logger.info(f"Inserted {len(detections)} detection records")
                
        except Exception as e:
            conn.rollback()
            logger.error("Error inserting detection records", error=str(e))
            raise
        finally:
            self.return_connection(conn)
    
    def _create_metadata_json(self, detection: DetectionResult) -> Dict[str, Any]:
        """Create metadata JSON for detection."""
        return {
            "detection_id": detection.detection_id,
            "processed_at": detection.processed_at.isoformat() if detection.processed_at else None,
            "image_info": {
                "filename": Path(detection.image_path).name,
                "directory": str(Path(detection.image_path).parent)
            }
        }
    
    def get_detection_stats(self) -> Dict[str, Any]:
        """Get statistics about detections."""
        conn = self.get_connection()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # Total detections
                cur.execute("SELECT COUNT(*) as total_detections FROM analytics.fct_image_detections")
                total_detections = cur.fetchone()['total_detections']
                
                # Object class distribution
                cur.execute("""
                    SELECT detected_object_class, COUNT(*) as count, 
                           AVG(confidence_score) as avg_confidence
                    FROM analytics.fct_image_detections 
                    GROUP BY detected_object_class 
                    ORDER BY count DESC
                """)
                class_distribution = cur.fetchall()
                
                # Confidence score distribution
                cur.execute("""
                    SELECT 
                        CASE 
                            WHEN confidence_score >= 0.9 THEN 'Very High (≥0.9)'
                            WHEN confidence_score >= 0.7 THEN 'High (0.7-0.9)'
                            WHEN confidence_score >= 0.5 THEN 'Medium (0.5-0.7)'
                            ELSE 'Low (<0.5)'
                        END as confidence_range,
                        COUNT(*) as count
                    FROM analytics.fct_image_detections 
                    GROUP BY confidence_range
                    ORDER BY count DESC
                """)
                confidence_distribution = cur.fetchall()
                
                return {
                    "total_detections": total_detections,
                    "class_distribution": [dict(row) for row in class_distribution],
                    "confidence_distribution": [dict(row) for row in confidence_distribution]
                }
                
        except Exception as e:
            logger.error("Error getting detection statistics", error=str(e))
            return {}
        finally:
            self.return_connection(conn)
    
    def close(self) -> None:
        """Close the connection pool."""
        if self.pool:
            self.pool.closeall()
            logger.info("Database connection pool closed")


class YOLODetector:
    """YOLO-based object detector."""
    
    def __init__(self, config: DetectionConfig):
        self.config = config
        self.model: Optional[YOLO] = None
        self._load_model()
    
    def _load_model(self) -> None:
        """Load YOLO model."""
        try:
            self.model = YOLO(self.config.model_path)
            logger.info(f"YOLO model loaded successfully", model_path=self.config.model_path)
        except Exception as e:
            logger.error("Failed to load YOLO model", error=str(e))
            raise
    
    def detect_objects(self, image_path: str) -> List[DetectionResult]:
        """Detect objects in a single image."""
        try:
            # Run inference
            results = self.model(
                image_path,
                conf=self.config.confidence_threshold,
                iou=self.config.iou_threshold,
                max_det=self.config.max_detections,
                device=self.config.device
            )
            
            detections = []
            for result in results:
                if result.boxes is not None:
                    for box in result.boxes:
                        # Extract detection information
                        cls_id = int(box.cls[0])
                        confidence = float(box.conf[0])
                        bbox = box.xyxy[0].cpu().numpy()  # x1, y1, x2, y2
                        
                        # Get class name
                        class_name = self.model.names[cls_id]
                        
                        # Create detection result
                        detection = DetectionResult(
                            image_path=image_path,
                            detected_object_class=class_name,
                            confidence_score=confidence,
                            bounding_box=tuple(bbox),
                            processed_at=datetime.now()
                        )
                        detections.append(detection)
            
            return detections
            
        except Exception as e:
            logger.error(f"Error detecting objects in {image_path}", error=str(e))
            return []
    
    def detect_objects_batch(self, image_paths: List[str]) -> List[DetectionResult]:
        """Detect objects in multiple images using batch processing."""
        all_detections = []
        
        # Process in batches
        for i in range(0, len(image_paths), self.config.batch_size):
            batch_paths = image_paths[i:i + self.config.batch_size]
            
            try:
                # Run batch inference
                results = self.model(
                    batch_paths,
                    conf=self.config.confidence_threshold,
                    iou=self.config.iou_threshold,
                    max_det=self.config.max_detections,
                    device=self.config.device
                )
                
                # Process results
                for result, image_path in zip(results, batch_paths):
                    if result.boxes is not None:
                        for box in result.boxes:
                            cls_id = int(box.cls[0])
                            confidence = float(box.conf[0])
                            bbox = box.xyxy[0].cpu().numpy()
                            
                            class_name = self.model.names[cls_id]
                            
                            detection = DetectionResult(
                                image_path=image_path,
                                detected_object_class=class_name,
                                confidence_score=confidence,
                                bounding_box=tuple(bbox),
                                processed_at=datetime.now()
                            )
                            all_detections.append(detection)
                            
            except Exception as e:
                logger.error(f"Error in batch processing", batch_start=i, error=str(e))
                continue
        
        return all_detections


class ImageProcessor:
    """Handles image processing and validation."""
    
    def __init__(self, config: DetectionConfig):
        self.config = config
    
    def get_image_paths(self, input_directories: List[str]) -> List[str]:
        """Get all valid image paths from input directories."""
        image_paths = []
        
        for directory in input_directories:
            if not os.path.exists(directory):
                logger.warning(f"Directory does not exist: {directory}")
                continue
            
            for format_ext in self.config.image_formats:
                pattern = os.path.join(directory, f"*{format_ext}")
                image_paths.extend(glob.glob(pattern))
                pattern = os.path.join(directory, f"*{format_ext.upper()}")
                image_paths.extend(glob.glob(pattern))
        
        # Remove duplicates and sort
        image_paths = sorted(list(set(image_paths)))
        logger.info(f"Found {len(image_paths)} images to process")
        
        return image_paths
    
    def validate_image(self, image_path: str) -> bool:
        """Validate if an image file is valid and readable."""
        try:
            with Image.open(image_path) as img:
                img.verify()
            return True
        except Exception:
            return False
    
    def get_image_info(self, image_path: str) -> Dict[str, Any]:
        """Get basic information about an image."""
        try:
            with Image.open(image_path) as img:
                return {
                    "width": img.width,
                    "height": img.height,
                    "mode": img.mode,
                    "format": img.format,
                    "size_bytes": os.path.getsize(image_path)
                }
        except Exception as e:
            logger.error(f"Error getting image info for {image_path}", error=str(e))
            return {}


class DetectionPipeline:
    """Main pipeline for object detection."""
    
    def __init__(self, db_config: DatabaseConfig, detection_config: DetectionConfig):
        self.db_manager = DatabaseManager(db_config)
        self.detector = YOLODetector(detection_config)
        self.image_processor = ImageProcessor(detection_config)
    
    def process_directories(self, input_directories: List[str], use_batch: bool = True) -> Dict[str, Any]:
        """Process images in input directories."""
        try:
            # Get image paths
            image_paths = self.image_processor.get_image_paths(input_directories)
            if not image_paths:
                logger.warning("No valid images found in input directories")
                return {"status": "no_images", "detections": []}
            
            # Validate images
            valid_images = [path for path in image_paths if self.image_processor.validate_image(path)]
            logger.info(f"Processing {len(valid_images)} valid images")
            
            # Run detection
            if use_batch:
                detections = self.detector.detect_objects_batch(valid_images)
            else:
                detections = []
                for image_path in valid_images:
                    detections.extend(self.detector.detect_objects(image_path))
            
            # Save to database
            if detections:
                self.db_manager.insert_detections(detections)
            
            # Get statistics
            stats = self.db_manager.get_detection_stats()
            
            return {
                "status": "success",
                "total_images": len(valid_images),
                "total_detections": len(detections),
                "detections": [asdict(d) for d in detections],
                "statistics": stats
            }
            
        except Exception as e:
            logger.error("Error in detection pipeline", error=str(e))
            return {"status": "error", "error": str(e)}
    
    def close(self) -> None:
        """Clean up resources."""
        self.db_manager.close()


def load_config_from_file(config_path: str) -> Tuple[DatabaseConfig, DetectionConfig]:
    """Load configuration from YAML file."""
    try:
        with open(config_path, 'r') as f:
            config_data = yaml.safe_load(f)
        
        db_config = DatabaseConfig(**config_data.get('database', {}))
        detection_config = DetectionConfig(**config_data.get('detection', {}))
        
        return db_config, detection_config
        
    except Exception as e:
        logger.error(f"Error loading config from {config_path}", error=str(e))
        # Return default configs
        return DatabaseConfig(), DetectionConfig()


def display_results(results: Dict[str, Any]) -> None:
    """Display detection results in a formatted table."""
    if results.get("status") != "success":
        console.print(f"[red]Processing failed: {results.get('error', 'Unknown error')}[/red]")
        return
    
    # Summary table
    summary_table = Table(title="Detection Summary")
    summary_table.add_column("Metric", style="cyan")
    summary_table.add_column("Value", style="green")
    
    summary_table.add_row("Total Images", str(results["total_images"]))
    summary_table.add_row("Total Detections", str(results["total_detections"]))
    
    console.print(summary_table)
    
    # Class distribution table
    if results.get("statistics", {}).get("class_distribution"):
        class_table = Table(title="Object Class Distribution")
        class_table.add_column("Class", style="cyan")
        class_table.add_column("Count", style="green")
        class_table.add_column("Avg Confidence", style="yellow")
        
        for class_info in results["statistics"]["class_distribution"]:
            class_table.add_row(
                class_info["detected_object_class"],
                str(class_info["count"]),
                f"{class_info['avg_confidence']:.3f}"
            )
        
        console.print(class_table)


@click.command()
@click.option('--input-dirs', '-i', multiple=True, required=True, help='Input directories containing images')
@click.option('--config-file', '-c', type=click.Path(exists=True), help='Configuration file path')
@click.option('--batch', '-b', is_flag=True, default=True, help='Use batch processing')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
def main(input_dirs: tuple, config_file: str, batch: bool, verbose: bool):
    """Main CLI entry point for YOLO object detection."""
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    try:
        # Load configuration
        if config_file:
            db_config, detection_config = load_config_from_file(config_file)
        else:
            db_config, detection_config = DatabaseConfig(), DetectionConfig()
        
        # Create and run pipeline
        pipeline = DetectionPipeline(db_config, detection_config)
        
        console.print(f"[green]Starting object detection on {len(input_dirs)} directories...[/green]")
        
        results = pipeline.process_directories(list(input_dirs), use_batch=batch)
        
        # Display results
        display_results(results)
        
        # Cleanup
        pipeline.close()
        
    except Exception as e:
        console.print(f"[red]Fatal error: {str(e)}[/red]")
        logger.error("Fatal error in main", error=str(e))


if __name__ == "__main__":
    main()
