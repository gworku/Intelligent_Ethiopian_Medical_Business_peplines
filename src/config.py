"""
Configuration management for Intelligent Ethiopian Medical Business Pipelines.

This module provides centralized configuration management using Pydantic settings,
environment variables, and configuration files.
"""

import os
from pathlib import Path
from typing import Optional, List, Dict, Any
from pydantic import BaseSettings, Field, validator
from pydantic_settings import BaseSettings as PydanticBaseSettings


class DatabaseSettings(BaseSettings):
    """Database configuration settings."""
    
    host: str = Field(default="localhost", env="DB_HOST")
    port: int = Field(default=5432, env="DB_PORT")
    database: str = Field(default="kara_medical_db", env="DB_NAME")
    username: str = Field(default="postgres", env="DB_USER")
    password: str = Field(default="", env="DB_PASSWORD")
    pool_size: int = Field(default=10, env="DB_POOL_SIZE")
    max_overflow: int = Field(default=20, env="DB_MAX_OVERFLOW")
    echo: bool = Field(default=False, env="DB_ECHO")
    
    @property
    def connection_string(self) -> str:
        """Generate database connection string."""
        return f"postgresql://{self.username}:{self.password}@{self.host}:{self.port}/{self.database}"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


class APISettings(BaseSettings):
    """API configuration settings."""
    
    title: str = Field(default="Ethiopian Medical Business Analytics API")
    version: str = Field(default="1.0.0")
    description: str = Field(default="Comprehensive API for Ethiopian medical business analytics")
    debug: bool = Field(default=False, env="DEBUG")
    host: str = Field(default="0.0.0.0", env="API_HOST")
    port: int = Field(default=8000, env="API_PORT")
    cors_origins: List[str] = Field(default=["*"], env="CORS_ORIGINS")
    api_key: str = Field(default="", env="API_KEY")
    rate_limit: int = Field(default=1000, env="RATE_LIMIT")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


class MLSettings(BaseSettings):
    """Machine Learning configuration settings."""
    
    model_path: str = Field(default="models/", env="ML_MODEL_PATH")
    confidence_threshold: float = Field(default=0.5, env="ML_CONFIDENCE_THRESHOLD")
    device: str = Field(default="auto", env="ML_DEVICE")
    batch_size: int = Field(default=16, env="ML_BATCH_SIZE")
    max_detections: int = Field(default=100, env="ML_MAX_DETECTIONS")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


class LoggingSettings(BaseSettings):
    """Logging configuration settings."""
    
    level: str = Field(default="INFO", env="LOG_LEVEL")
    format: str = Field(default="json", env="LOG_FORMAT")
    file_path: Optional[str] = Field(default=None, env="LOG_FILE_PATH")
    max_size: int = Field(default=100, env="LOG_MAX_SIZE")  # MB
    backup_count: int = Field(default=5, env="LOG_BACKUP_COUNT")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


class SecuritySettings(BaseSettings):
    """Security configuration settings."""
    
    secret_key: str = Field(default="", env="SECRET_KEY")
    algorithm: str = Field(default="HS256", env="ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, env="ACCESS_TOKEN_EXPIRE_MINUTES")
    refresh_token_expire_days: int = Field(default=7, env="REFRESH_TOKEN_EXPIRE_DAYS")
    
    @validator("secret_key", pre=True, always=True)
    def generate_secret_key(cls, v):
        """Generate secret key if not provided."""
        if not v:
            import secrets
            return secrets.token_urlsafe(32)
        return v
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


class Settings(PydanticBaseSettings):
    """Main application settings."""
    
    # Environment
    environment: str = Field(default="development", env="ENVIRONMENT")
    project_name: str = Field(default="Intelligent Ethiopian Medical Business Pipelines")
    
    # Sub-settings
    database: DatabaseSettings = DatabaseSettings()
    api: APISettings = APISettings()
    ml: MLSettings = MLSettings()
    logging: LoggingSettings = LoggingSettings()
    security: SecuritySettings = SecuritySettings()
    
    # Paths
    base_dir: Path = Field(default=Path(__file__).parent.parent)
    src_dir: Path = Field(default=Path(__file__).parent)
    logs_dir: Path = Field(default=Path(__file__).parent.parent / "logs")
    models_dir: Path = Field(default=Path(__file__).parent.parent / "models")
    data_dir: Path = Path = Field(default=Path(__file__).parent.parent / "data")
    
    @validator("base_dir", "src_dir", "logs_dir", "models_dir", "data_dir", pre=True)
    def create_directories(cls, v):
        """Create directories if they don't exist."""
        if isinstance(v, Path):
            v.mkdir(parents=True, exist_ok=True)
        return v
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# Global settings instance
settings = Settings()


def get_settings() -> Settings:
    """Get application settings."""
    return settings


def reload_settings() -> Settings:
    """Reload application settings."""
    global settings
    settings = Settings()
    return settings
