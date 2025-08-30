"""
Intelligent Ethiopian Medical Business Pipelines

A comprehensive platform for revolutionizing Ethiopian healthcare through
intelligent business solutions, AI-powered analytics, and automated processes.

Author: Gworku
Email: gworku3654@gmail.com
Version: 1.0.0
"""

__version__ = "1.0.0"
__author__ = "Girma worku"
__email__ = "gworku3654@gmail.com"
__description__ = "Intelligent Ethiopian Medical Business Pipelines"

# Import main modules for easy access
from . import config
from . import database
from . import models
from . import schemas
from . import services
from . import utils

__all__ = [
    "config",
    "database", 
    "models",
    "schemas",
    "services",
    "utils",
    "__version__",
    "__author__",
    "__email__",
    "__description__"
]
