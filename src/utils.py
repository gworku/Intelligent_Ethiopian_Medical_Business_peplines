"""
Utility functions for Intelligent Ethiopian Medical Business Pipelines.

This module provides common utility functions, decorators, and helpers
used throughout the application.
"""

import asyncio
import functools
import hashlib
import json
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union, TypeVar
from functools import wraps
import structlog
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.panel import Panel

from .config import get_settings

# Type variables for generic functions
T = TypeVar('T')
F = TypeVar('F', bound=Callable[..., Any])

# Configure structured logging
logger = structlog.get_logger(__name__)
console = Console()

# Global settings
settings = get_settings()


# =============================================================================
# DECORATORS
# =============================================================================

def retry(max_attempts: int = 3, delay: float = 1.0, backoff: float = 2.0):
    """
    Retry decorator with exponential backoff.
    
    Args:
        max_attempts: Maximum number of retry attempts
        delay: Initial delay between retries in seconds
        backoff: Multiplier for delay after each retry
    """
    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            current_delay = delay
            
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        logger.warning(
                            f"Attempt {attempt + 1} failed, retrying in {current_delay}s",
                            function=func.__name__,
                            error=str(e)
                        )
                        time.sleep(current_delay)
                        current_delay *= backoff
            
            logger.error(
                f"All {max_attempts} attempts failed",
                function=func.__name__,
                error=str(last_exception)
            )
            raise last_exception
        
        return wrapper
    return decorator


def cache_result(ttl_seconds: int = 300):
    """
    Cache function results with TTL.
    
    Args:
        ttl_seconds: Time to live for cached results in seconds
    """
    def decorator(func: F) -> F:
        cache = {}
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Create cache key from function name and arguments
            key = f"{func.__name__}:{hash(str(args) + str(sorted(kwargs.items()))}"
            current_time = time.time()
            
            # Check if cached result exists and is still valid
            if key in cache:
                result, timestamp = cache[key]
                if current_time - timestamp < ttl_seconds:
                    logger.debug("Returning cached result", function=func.__name__)
                    return result
            
            # Execute function and cache result
            result = func(*args, **kwargs)
            cache[key] = (result, current_time)
            
            return result
        
        return wrapper
    return decorator


def log_execution_time(func: F) -> F:
    """Log function execution time."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            execution_time = time.time() - start_time
            logger.info(
                "Function executed successfully",
                function=func.__name__,
                execution_time=f"{execution_time:.3f}s"
            )
            return result
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(
                "Function execution failed",
                function=func.__name__,
                execution_time=f"{execution_time:.3f}s",
                error=str(e)
            )
            raise
    
    return wrapper


def validate_input(*required_fields: str):
    """Validate that required fields are present in input data."""
    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Check if first argument is a dict-like object
            if args and hasattr(args[0], '__getitem__'):
                data = args[0]
                missing_fields = [field for field in required_fields if field not in data]
                if missing_fields:
                    raise ValueError(f"Missing required fields: {missing_fields}")
            
            return func(*args, **kwargs)
        return wrapper
    return decorator


# =============================================================================
# ASYNC UTILITIES
# =============================================================================

async def run_with_timeout(func: Callable, timeout: float, *args, **kwargs) -> Any:
    """
    Run function with timeout.
    
    Args:
        func: Function to execute
        timeout: Timeout in seconds
        *args: Function arguments
        **kwargs: Function keyword arguments
    
    Returns:
        Function result
    
    Raises:
        asyncio.TimeoutError: If function execution times out
    """
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(func, *args, **kwargs),
            timeout=timeout
        )
    except asyncio.TimeoutError:
        logger.error("Function execution timed out", function=func.__name__, timeout=timeout)
        raise


async def batch_process(
    items: List[Any],
    processor: Callable,
    batch_size: int = 100,
    max_concurrent: int = 5
) -> List[Any]:
    """
    Process items in batches with concurrency control.
    
    Args:
        items: List of items to process
        processor: Function to process each item
        batch_size: Number of items per batch
        max_concurrent: Maximum concurrent batches
    
    Returns:
        List of processed results
    """
    results = []
    
    for i in range(0, len(items), batch_size):
        batch = items[i:i + batch_size]
        
        # Process batch with semaphore to limit concurrency
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def process_batch(batch_items):
            async with semaphore:
                tasks = [asyncio.to_thread(processor, item) for item in batch_items]
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                return batch_results
        
        batch_results = await process_batch(batch)
        results.extend(batch_results)
    
    return results


# =============================================================================
# DATA PROCESSING UTILITIES
# =============================================================================

def generate_hash(data: Union[str, bytes, dict]) -> str:
    """
    Generate SHA-256 hash for data.
    
    Args:
        data: Data to hash
    
    Returns:
        Hexadecimal hash string
    """
    if isinstance(data, dict):
        data = json.dumps(data, sort_keys=True)
    if isinstance(data, str):
        data = data.encode('utf-8')
    
    return hashlib.sha256(data).hexdigest()


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename for safe file system operations.
    
    Args:
        filename: Original filename
    
    Returns:
        Sanitized filename
    """
    import re
    # Remove or replace unsafe characters
    sanitized = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # Remove leading/trailing spaces and dots
    sanitized = sanitized.strip(' .')
    # Limit length
    if len(sanitized) > 255:
        name, ext = sanitized.rsplit('.', 1) if '.' in sanitized else (sanitized, '')
        sanitized = name[:255-len(ext)-1] + ('.' + ext if ext else '')
    
    return sanitized or 'unnamed_file'


def chunk_list(data: List[Any], chunk_size: int) -> List[List[Any]]:
    """
    Split list into chunks of specified size.
    
    Args:
        data: List to split
        chunk_size: Size of each chunk
    
    Returns:
        List of chunks
    """
    return [data[i:i + chunk_size] for i in range(0, len(data), chunk_size)]


def flatten_list(nested_list: List[Any]) -> List[Any]:
    """
    Flatten nested list structure.
    
    Args:
        nested_list: Nested list to flatten
    
    Returns:
        Flattened list
    """
    flattened = []
    for item in nested_list:
        if isinstance(item, list):
            flattened.extend(flatten_list(item))
        else:
            flattened.append(item)
    return flattened


# =============================================================================
# TIME UTILITIES
# =============================================================================

def format_duration(seconds: float) -> str:
    """
    Format duration in human-readable format.
    
    Args:
        seconds: Duration in seconds
    
    Returns:
        Formatted duration string
    """
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}m"
    elif seconds < 86400:
        hours = seconds / 3600
        return f"{hours:.1f}h"
    else:
        days = seconds / 86400
        return f"{days:.1f}d"


def is_business_hours(timestamp: datetime = None) -> bool:
    """
    Check if timestamp is during business hours (9 AM - 5 PM, Monday-Friday).
    
    Args:
        timestamp: Timestamp to check (defaults to current time)
    
    Returns:
        True if during business hours, False otherwise
    """
    if timestamp is None:
        timestamp = datetime.now()
    
    # Check if it's a weekday
    if timestamp.weekday() >= 5:  # Saturday = 5, Sunday = 6
        return False
    
    # Check if it's between 9 AM and 5 PM
    start_time = timestamp.replace(hour=9, minute=0, second=0, microsecond=0)
    end_time = timestamp.replace(hour=17, minute=0, second=0, microsecond=0)
    
    return start_time <= timestamp <= end_time


def get_ethiopian_timezone_offset() -> int:
    """Get Ethiopian timezone offset in hours from UTC."""
    # Ethiopia is UTC+3
    return 3


# =============================================================================
# RICH CONSOLE UTILITIES
# =============================================================================

def display_progress_bar(
    total: int,
    description: str = "Processing",
    show_percentage: bool = True
) -> Progress:
    """
    Create and display a progress bar.
    
    Args:
        total: Total number of items
        description: Description for the progress bar
        show_percentage: Whether to show percentage
    
    Returns:
        Progress object
    """
    columns = [
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%") if show_percentage else TextColumn(""),
    ]
    
    return Progress(*columns, console=console)


def create_info_table(title: str, data: Dict[str, Any]) -> Table:
    """
    Create an information table.
    
    Args:
        title: Table title
        data: Data to display in the table
    
    Returns:
        Rich Table object
    """
    table = Table(title=title)
    table.add_column("Property", style="cyan", no_wrap=True)
    table.add_column("Value", style="green")
    
    for key, value in data.items():
        table.add_row(str(key), str(value))
    
    return table


def display_status_panel(
    title: str,
    content: str,
    status: str = "info"
) -> Panel:
    """
    Create a status panel.
    
    Args:
        title: Panel title
        content: Panel content
        status: Status type (info, success, warning, error)
    
    Returns:
        Rich Panel object
    """
    border_styles = {
        "info": "blue",
        "success": "green",
        "warning": "yellow",
        "error": "red"
    }
    
    border_style = border_styles.get(status, "blue")
    
    return Panel(
        content,
        title=title,
        border_style=border_style
    )


# =============================================================================
# FILE UTILITIES
# =============================================================================

def ensure_directory(path: Union[str, Path]) -> Path:
    """
    Ensure directory exists, create if it doesn't.
    
    Args:
        path: Directory path
    
    Returns:
        Path object for the directory
    """
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_file_size_mb(file_path: Union[str, Path]) -> float:
    """
    Get file size in megabytes.
    
    Args:
        file_path: Path to the file
    
    Returns:
        File size in MB
    """
    file_path = Path(file_path)
    if file_path.exists():
        return file_path.stat().st_size / (1024 * 1024)
    return 0.0


def get_file_extension(file_path: Union[str, Path]) -> str:
    """
    Get file extension.
    
    Args:
        file_path: Path to the file
    
    Returns:
        File extension (without dot)
    """
    return Path(file_path).suffix.lower().lstrip('.')


# =============================================================================
# VALIDATION UTILITIES
# =============================================================================

def validate_email(email: str) -> bool:
    """
    Validate email address format.
    
    Args:
        email: Email address to validate
    
    Returns:
        True if valid, False otherwise
    """
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def validate_phone_number(phone: str) -> bool:
    """
    Validate Ethiopian phone number format.
    
    Args:
        phone: Phone number to validate
    
    Returns:
        True if valid, False otherwise
    """
    import re
    # Ethiopian phone number patterns
    patterns = [
        r'^\+251[0-9]{9}$',  # +251xxxxxxxxx
        r'^0[0-9]{9}$',      # 0xxxxxxxxx
        r'^251[0-9]{9}$'     # 251xxxxxxxxx
    ]
    
    return any(bool(re.match(pattern, phone)) for pattern in patterns)


def validate_ethiopian_id(id_number: str) -> bool:
    """
    Validate Ethiopian ID number format.
    
    Args:
        id_number: ID number to validate
    
    Returns:
        True if valid, False otherwise
    """
    import re
    # Ethiopian ID number pattern (10 digits)
    pattern = r'^[0-9]{10}$'
    return bool(re.match(pattern, id_number))


# =============================================================================
# PERFORMANCE UTILITIES
# =============================================================================

class PerformanceTimer:
    """Context manager for timing code execution."""
    
    def __init__(self, name: str = "Operation"):
        self.name = name
        self.start_time = None
        self.end_time = None
    
    def __enter__(self):
        self.start_time = time.time()
        logger.info(f"Starting {self.name}")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.end_time = time.time()
        duration = self.end_time - self.start_time
        logger.info(
            f"Completed {self.name}",
            duration=f"{duration:.3f}s"
        )
    
    @property
    def duration(self) -> float:
        """Get execution duration in seconds."""
        if self.start_time and self.end_time:
            return self.end_time - self.start_time
        elif self.start_time:
            return time.time() - self.start_time
        return 0.0


def measure_performance(func: F) -> F:
    """Decorator to measure function performance."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        with PerformanceTimer(func.__name__):
            return func(*args, **kwargs)
    return wrapper
