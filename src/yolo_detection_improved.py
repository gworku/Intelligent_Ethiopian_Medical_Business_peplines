"""
Improved YOLO Object Detection for Ethiopian Medical Business Analytics Platform

This enhanced module provides computer vision capabilities to detect and classify objects
in medical product images using YOLOv8, with improved error handling, performance monitoring,
and integration with the new infrastructure.
"""

import os
import glob
import logging
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Any, Generator
from dataclasses import dataclass, asdict
from datetime import datetime
import asyncio
from concurrent.futures import ThreadPoolExecutor
import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.table import Table
from rich.panel import Panel
import pandas as pd
import numpy as np
import structlog
from pydantic import BaseModel, Field, validator
import yaml

# Import our improved modules
from .config import get_settings, Settings
from .database import get_db, get_db_context
from .utils import (
    retry, cache_result, log_execution_time, validate_input,
    PerformanceTimer, display_progress_bar, create_info_table,
    display_status_panel, ensure_directory, sanitize_filename
)

# Configure structured logging
logger = structlog.get_logger(__name__)
console = Console()

# Get global settings
settings = get_settings()


class DetectionConfig(BaseModel):
    """Enhanced object detection configuration model."""
    
    model_path: str = Field(
        default="yolov8n.pt",
        description="YOLO model path"
    )
    confidence_threshold: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Minimum confidence score"
    )
    iou_threshold: float = Field(
        default=0.45,
        ge=0.0,
        le=1.0,
        description="IoU threshold for NMS"
    )
    max_detections: int = Field(
        default=100,
        ge=1,
        description="Maximum detections per image"
    )
    image_formats: List[str] = Field(
        default=[".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".webp"],
        description="Supported image formats"
    )
    batch_size: int = Field(
        default=16,
        ge=1,
        le=128,
        description="Batch size for processing"
    )
    device: str = Field(
        default="auto",
        description="Device to use (cpu, cuda, auto)"
    )
    save_results: bool = Field(
        default=True,
        description="Save detection results to disk"
    )
    output_dir: str = Field(
        default="detection_results",
        description="Output directory for results"
    )
    
    @validator('model_path')
    def validate_model_path(cls, v):
        """Validate model path exists or can be downloaded."""
        if not os.path.exists(v) and not v.startswith(('yolov8n', 'yolov8s', 'yolov8m', 'yolov8l', 'yolov8x')):
            raise ValueError(f"Model path {v} does not exist and is not a valid YOLO model name")
        return v


@dataclass
class DetectionResult:
    """Enhanced structured detection result."""
    image_path: str
    detected_object_class: str
    confidence_score: float
    bounding_box: Tuple[float, float, float, float]
    detection_id: Optional[int] = None
    processed_at: Optional[datetime] = None
    model_version: Optional[str] = None
    processing_time: Optional[float] = None
    image_size: Optional[Tuple[int, int]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for database storage."""
        return {
            'image_path': self.image_path,
            'detected_object_class': self.detected_object_class,
            'confidence_score': self.confidence_score,
            'bounding_box': self.bounding_box,
            'processed_at': self.processed_at or datetime.now(),
            'model_version': self.model_version,
            'processing_time': self.processing_time,
            'image_width': self.image_size[0] if self.image_size else None,
            'image_height': self.image_size[1] if self.image_size else None
        }


class YOLODetector:
    """Enhanced YOLO object detector with improved error handling and performance monitoring."""
    
    def __init__(self, config: DetectionConfig):
        self.config = config
        self.model = None
        self.device = self._determine_device()
        self._load_model()
    
    def _determine_device(self) -> str:
        """Determine the best available device for YOLO."""
        if self.config.device == "auto":
            try:
                import torch
                if torch.cuda.is_available():
                    return "cuda"
                elif hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
                    return "mps"  # Apple Silicon
                else:
                    return "cpu"
            except ImportError:
                return "cpu"
        return self.config.device
    
    @retry(max_attempts=3, delay=2.0)
    def _load_model(self) -> None:
        """Load YOLO model with retry logic."""
        try:
            from ultralytics import YOLO
            
            logger.info("Loading YOLO model", model_path=self.config.model_path, device=self.device)
            
            # Load model
            self.model = YOLO(self.config.model_path)
            
            # Move to appropriate device
            if self.device == "cuda":
                self.model.to("cuda")
            elif self.device == "mps":
                self.model.to("mps")
            
            logger.info("YOLO model loaded successfully", device=self.device)
            
        except Exception as e:
            logger.error("Failed to load YOLO model", error=str(e))
            raise
    
    @log_execution_time
    def detect_objects(self, image_path: str) -> List[DetectionResult]:
        """Detect objects in a single image."""
        try:
            if not self.model:
                raise RuntimeError("YOLO model not loaded")
            
            # Load and preprocess image
            image = self._load_image(image_path)
            if image is None:
                return []
            
            # Perform detection
            start_time = datetime.now()
            results = self.model(
                image,
                conf=self.config.confidence_threshold,
                iou=self.config.iou_threshold,
                max_det=self.config.max_detections,
                verbose=False
            )
            processing_time = (datetime.now() - start_time).total_seconds()
            
            # Process results
            detections = []
            for result in results:
                if result.boxes is not None:
                    for box in result.boxes:
                        if box.conf is not None and box.cls is not None:
                            detection = DetectionResult(
                                image_path=image_path,
                                detected_object_class=self.model.names[int(box.cls)],
                                confidence_score=float(box.conf),
                                bounding_box=tuple(box.xyxy[0].cpu().numpy()),
                                processed_at=datetime.now(),
                                model_version=self.model.ckpt_path or "unknown",
                                processing_time=processing_time,
                                image_size=image.size if hasattr(image, 'size') else None
                            )
                            detections.append(detection)
            
            logger.info(
                "Object detection completed",
                image_path=image_path,
                detections_count=len(detections),
                processing_time=processing_time
            )
            
            return detections
            
        except Exception as e:
            logger.error("Object detection failed", image_path=image_path, error=str(e))
            return []
    
    def _load_image(self, image_path: str):
        """Load and validate image."""
        try:
            from PIL import Image
            
            if not os.path.exists(image_path):
                logger.warning("Image file not found", image_path=image_path)
                return None
            
            # Check file size
            file_size = os.path.getsize(image_path) / (1024 * 1024)  # MB
            if file_size > 100:  # 100MB limit
                logger.warning("Image file too large", image_path=image_path, size_mb=file_size)
                return None
            
            # Load image
            image = Image.open(image_path)
            
            # Convert to RGB if necessary
            if image.mode != 'RGB':
                image = image.convert('RGB')
            
            return image
            
        except Exception as e:
            logger.error("Failed to load image", image_path=image_path, error=str(e))
            return None
    
    @log_execution_time
    def batch_detect(self, image_paths: List[str]) -> List[DetectionResult]:
        """Detect objects in multiple images using batch processing."""
        try:
            if not self.model:
                raise RuntimeError("YOLO model not loaded")
            
            logger.info("Starting batch detection", image_count=len(image_paths))
            
            all_detections = []
            
            # Process in batches
            for i in range(0, len(image_paths), self.config.batch_size):
                batch = image_paths[i:i + self.config.batch_size]
                
                with PerformanceTimer(f"Batch {i//self.config.batch_size + 1}"):
                    batch_detections = self.model(
                        batch,
                        conf=self.config.confidence_threshold,
                        iou=self.config.iou_threshold,
                        max_det=self.config.max_detections,
                        verbose=False
                    )
                    
                    # Process batch results
                    for j, result in enumerate(batch_detections):
                        if result.boxes is not None:
                            for box in result.boxes:
                                if box.conf is not None and box.cls is not None:
                                    detection = DetectionResult(
                                        image_path=batch[j],
                                        detected_object_class=self.model.names[int(box.cls)],
                                        confidence_score=float(box.conf),
                                        bounding_box=tuple(box.xyxy[0].cpu().numpy()),
                                        processed_at=datetime.now(),
                                        model_version=self.model.ckpt_path or "unknown",
                                        image_size=None  # Would need to load image to get size
                                    )
                                    all_detections.append(detection)
            
            logger.info("Batch detection completed", total_detections=len(all_detections))
            return all_detections
            
        except Exception as e:
            logger.error("Batch detection failed", error=str(e))
            return []


class DetectionPipeline:
    """Enhanced detection pipeline with improved error handling and monitoring."""
    
    def __init__(self, config: DetectionConfig):
        self.config = config
        self.detector = YOLODetector(config)
        self.output_dir = Path(config.output_dir)
        ensure_directory(self.output_dir)
    
    @log_execution_time
    def process_directory(self, input_dir: str, use_batch: bool = True) -> Dict[str, Any]:
        """Process all images in a directory."""
        try:
            input_path = Path(input_dir)
            if not input_path.exists():
                raise ValueError(f"Input directory does not exist: {input_dir}")
            
            # Find all image files
            image_files = self._find_image_files(input_path)
            if not image_files:
                logger.warning("No image files found", directory=input_dir)
                return {"status": "no_images", "total_images": 0}
            
            logger.info("Starting directory processing", directory=input_dir, image_count=len(image_files))
            
            # Process images
            if use_batch and len(image_files) > 1:
                detections = self.detector.batch_detect(image_files)
            else:
                detections = []
                for image_file in image_files:
                    file_detections = self.detector.detect_objects(str(image_file))
                    detections.extend(file_detections)
            
            # Save results
            if self.config.save_results:
                self._save_results(detections, input_dir)
            
            # Generate statistics
            stats = self._generate_statistics(detections)
            
            return {
                "status": "success",
                "total_images": len(image_files),
                "total_detections": len(detections),
                "statistics": stats
            }
            
        except Exception as e:
            logger.error("Directory processing failed", directory=input_dir, error=str(e))
            return {"status": "error", "error": str(e)}
    
    def _find_image_files(self, directory: Path) -> List[str]:
        """Find all image files in directory."""
        image_files = []
        for format_ext in self.config.image_formats:
            pattern = str(directory / f"*{format_ext}")
            image_files.extend(glob.glob(pattern))
            pattern = str(directory / f"*{format_ext.upper()}")
            image_files.extend(glob.glob(pattern))
        
        return sorted(list(set(image_files)))  # Remove duplicates
    
    def _save_results(self, detections: List[DetectionResult], input_dir: str) -> None:
        """Save detection results to file."""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            input_name = Path(input_dir).name
            output_file = self.output_dir / f"detections_{input_name}_{timestamp}.json"
            
            # Convert to serializable format
            results_data = []
            for detection in detections:
                detection_dict = detection.to_dict()
                # Convert datetime to string for JSON serialization
                if detection_dict['processed_at']:
                    detection_dict['processed_at'] = detection_dict['processed_at'].isoformat()
                results_data.append(detection_dict)
            
            # Save to JSON
            import json
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(results_data, f, indent=2, ensure_ascii=False)
            
            logger.info("Results saved", output_file=str(output_file))
            
        except Exception as e:
            logger.error("Failed to save results", error=str(e))
    
    def _generate_statistics(self, detections: List[DetectionResult]) -> Dict[str, Any]:
        """Generate statistics from detection results."""
        if not detections:
            return {}
        
        # Class distribution
        class_counts = {}
        confidence_scores = {}
        
        for detection in detections:
            class_name = detection.detected_object_class
            class_counts[class_name] = class_counts.get(class_name, 0) + 1
            
            if class_name not in confidence_scores:
                confidence_scores[class_name] = []
            confidence_scores[class_name].append(detection.confidence_score)
        
        # Calculate statistics
        class_distribution = []
        for class_name, count in class_counts.items():
            avg_confidence = sum(confidence_scores[class_name]) / len(confidence_scores[class_name])
            class_distribution.append({
                "detected_object_class": class_name,
                "count": count,
                "avg_confidence": avg_confidence
            })
        
        # Sort by count
        class_distribution.sort(key=lambda x: x["count"], reverse=True)
        
        return {
            "class_distribution": class_distribution,
            "total_classes": len(class_counts),
            "avg_confidence": sum(d.confidence_score for d in detections) / len(detections),
            "processing_times": [d.processing_time for d in detections if d.processing_time]
        }


def display_results(results: Dict[str, Any]) -> None:
    """Display detection results in a formatted table."""
    if results.get("status") != "success":
        error_panel = display_status_panel(
            "Processing Failed",
            f"Error: {results.get('error', 'Unknown error')}",
            "error"
        )
        console.print(error_panel)
        return
    
    # Summary table
    summary_data = {
        "Total Images": results["total_images"],
        "Total Detections": results["total_detections"],
        "Status": "✅ Success"
    }
    
    summary_table = create_info_table("Detection Summary", summary_data)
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
@click.option('--save-results', '-s', is_flag=True, default=True, help='Save results to file')
def main(input_dirs: tuple, config_file: str, batch: bool, verbose: bool, save_results: bool):
    """Enhanced CLI entry point for YOLO object detection."""
    try:
        # Set logging level
        if verbose:
            logging.getLogger().setLevel(logging.DEBUG)
        
        # Load configuration
        if config_file:
            with open(config_file, 'r') as f:
                config_data = yaml.safe_load(f)
            detection_config = DetectionConfig(**config_data.get('detection', {}))
        else:
            detection_config = DetectionConfig()
        
        # Override save results setting
        detection_config.save_results = save_results
        
        # Create and run pipeline
        pipeline = DetectionPipeline(detection_config)
        
        console.print(f"[green]Starting enhanced object detection on {len(input_dirs)} directories...[/green]")
        
        # Process each directory
        all_results = []
        for input_dir in input_dirs:
            with PerformanceTimer(f"Processing {input_dir}"):
                results = pipeline.process_directory(input_dir, use_batch=batch)
                all_results.append(results)
        
        # Display results
        for i, results in enumerate(all_results):
            console.print(f"\n[blue]Results for directory: {input_dirs[i]}[/blue]")
            display_results(results)
        
        # Overall summary
        total_images = sum(r.get("total_images", 0) for r in all_results)
        total_detections = sum(r.get("total_detections", 0) for r in all_results)
        
        summary_panel = display_status_panel(
            "Overall Summary",
            f"Total Images Processed: {total_images}\n"
            f"Total Detections: {total_detections}\n"
            f"Directories Processed: {len(input_dirs)}",
            "success"
        )
        console.print(summary_panel)
        
    except Exception as e:
        error_panel = display_status_panel(
            "Fatal Error",
            f"Error: {str(e)}",
            "error"
        )
        console.print(error_panel)
        logger.error("Fatal error in main", error=str(e))
        raise


if __name__ == "__main__":
    main()
