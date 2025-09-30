"""Shared utility functions for finance-central applications."""

import os
import logging
from datetime import datetime, date
from pathlib import Path
from typing import Optional, Dict, Any, Union
from collections import defaultdict

logger = logging.getLogger(__name__)


def setup_logging(name: str, level: str = "INFO") -> logging.Logger:
    """Set up logging for an application.
    
    Args:
        name: Logger name (typically __name__)
        level: Logging level (DEBUG, INFO, WARNING, ERROR)
        
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    
    logger.setLevel(getattr(logging, level.upper()))
    return logger


def ensure_directory(path: Union[str, Path]) -> Path:
    """Ensure a directory exists, create if necessary.
    
    Args:
        path: Directory path to ensure
        
    Returns:
        Path object for the directory
    """
    path_obj = Path(path)
    path_obj.mkdir(parents=True, exist_ok=True)
    return path_obj


def get_output_filename(base_name: str, extension: str = ".pdf", 
                       timestamp: bool = True, 
                       output_dir: Optional[Union[str, Path]] = None) -> Path:
    """Generate a standardized output filename.
    
    Args:
        base_name: Base name for the file
        extension: File extension (including dot)
        timestamp: Whether to include timestamp
        output_dir: Output directory (default: project outputs dir)
        
    Returns:
        Complete path for the output file
    """
    if output_dir is None:
        project_root = Path(__file__).parent.parent
        output_dir = project_root / "outputs"
    
    output_path = ensure_directory(output_dir)
    
    if timestamp:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{base_name}_{ts}{extension}"
    else:
        filename = f"{base_name}{extension}"
    
    return output_path / filename


def create_empty_totals() -> Dict[str, Union[int, float]]:
    """Create an empty totals dictionary.
    
    Returns:
        Dictionary with zero values for common financial totals
    """
    return {
        "net_amount": 0.0,
        "net_discount": 0.0, 
        "late_fee": 0.0,
        "count": 0
    }


def parse_month_year(month_year_str: str) -> tuple[int, int]:
    """Parse a month/year string into month and year integers.
    
    Args:
        month_year_str: String in format "MM/YYYY" or "YYYY-MM"
        
    Returns:
        Tuple of (month, year)
        
    Raises:
        ValueError: If string cannot be parsed
    """
    try:
        if "/" in month_year_str:
            month_str, year_str = month_year_str.split("/")
        elif "-" in month_year_str:
            year_str, month_str = month_year_str.split("-")
        else:
            raise ValueError("Invalid format")
            
        month = int(month_str)
        year = int(year_str)
        
        if not (1 <= month <= 12):
            raise ValueError(f"Month must be 1-12, got {month}")
            
        if not (2000 <= year <= 2030):
            raise ValueError(f"Year must be 2000-2030, got {year}")
            
        return month, year
        
    except (ValueError, AttributeError) as e:
        raise ValueError(f"Cannot parse '{month_year_str}' as month/year: {e}")


def get_month_name(month: int) -> str:
    """Get the full name of a month.
    
    Args:
        month: Month number (1-12)
        
    Returns:
        Full month name
    """
    months = [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ]
    
    if not (1 <= month <= 12):
        raise ValueError(f"Month must be 1-12, got {month}")
        
    return months[month - 1]


def safe_float(value: Any, default: float = 0.0) -> float:
    """Safely convert a value to float.
    
    Args:
        value: Value to convert
        default: Default value if conversion fails
        
    Returns:
        Float value or default
    """
    try:
        return float(value) if value is not None else default
    except (ValueError, TypeError):
        return default


def safe_int(value: Any, default: int = 0) -> int:
    """Safely convert a value to int.
    
    Args:
        value: Value to convert
        default: Default value if conversion fails
        
    Returns:
        Int value or default
    """
    try:
        return int(value) if value is not None else default
    except (ValueError, TypeError):
        return default