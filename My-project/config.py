"""
Configuration management for Ethiopian Medical Business Analytics Platform

This module provides configuration settings for the FastAPI application,
including environment variables, database settings, and security configurations.
"""

import os
from typing import List, Optional
from functools import lru_cache
from pydantic import BaseSettings, Field, validator


class Settings(BaseSettings):
    """Application settings."""
    
    # Application settings
    APP_NAME: str = Field(default="Ethiopian Medical Business Analytics API", description="Application name")
    APP_VERSION: str = Field(default="1.0.0", description="Application version")
    DEBUG: bool = Field(default=False, description="Debug mode")
    ENVIRONMENT: str = Field(default="production", description="Environment (development, staging, production)")
    
    # Server settings
    HOST: str = Field(default="0.0.0.0", description="Server host")
    PORT: int = Field(default=8000, description="Server port")
    WORKERS: int = Field(default=1, description="Number of worker processes")
    
    # Database settings
    DATABASE_URL: str = Field(..., description="Database connection string")
    DB_HOST: str = Field(default="localhost", description="Database host")
    DB_PORT: int = Field(default=5432, description="Database port")
    DB_NAME: str = Field(default="kara_medical_db", description="Database name")
    DB_USER: str = Field(default="postgres", description="Database user")
    DB_PASSWORD: str = Field(..., description="Database password")
    DB_POOL_SIZE: int = Field(default=10, description="Database connection pool size")
    DB_MAX_OVERFLOW: int = Field(default=20, description="Database max overflow")
    DB_POOL_TIMEOUT: int = Field(default=30, description="Database pool timeout")
    
    # Security settings
    SECRET_KEY: str = Field(..., description="Secret key for JWT tokens")
    ALGORITHM: str = Field(default="HS256", description="JWT algorithm")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, description="Access token expiry time")
    API_KEY_HEADER: str = Field(default="X-API-Key", description="API key header name")
    API_KEY: str = Field(..., description="API key for authentication")
    
    # CORS settings
    ALLOWED_ORIGINS: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:8080"],
        description="Allowed CORS origins"
    )
    ALLOWED_HOSTS: List[str] = Field(
        default=["localhost", "127.0.0.1"],
        description="Allowed hosts"
    )
    
    # Rate limiting
    RATE_LIMIT_PER_HOUR: int = Field(default=1000, description="Rate limit per hour per API key")
    RATE_LIMIT_PER_MINUTE: int = Field(default=60, description="Rate limit per minute per API key")
    
    # Logging
    LOG_LEVEL: str = Field(default="INFO", description="Logging level")
    LOG_FORMAT: str = Field(default="json", description="Log format")
    LOG_FILE: Optional[str] = Field(default=None, description="Log file path")
    
    # Monitoring
    ENABLE_METRICS: bool = Field(default=True, description="Enable metrics collection")
    METRICS_PORT: int = Field(default=9090, description="Metrics port")
    
    # Cache settings
    REDIS_URL: Optional[str] = Field(default=None, description="Redis connection URL")
    CACHE_TTL: int = Field(default=3600, description="Cache TTL in seconds")
    
    # External services
    TELEGRAM_API_ID: Optional[str] = Field(default=None, description="Telegram API ID")
    TELEGRAM_API_HASH: Optional[str] = Field(default=None, description="Telegram API Hash")
    
    # File storage
    UPLOAD_DIR: str = Field(default="uploads", description="Upload directory")
    MAX_FILE_SIZE: int = Field(default=10 * 1024 * 1024, description="Maximum file size in bytes")
    ALLOWED_FILE_TYPES: List[str] = Field(
        default=["jpg", "jpeg", "png", "gif", "pdf", "txt"],
        description="Allowed file types"
    )
    
    @validator("DATABASE_URL", pre=True)
    def assemble_db_url(cls, v: Optional[str], values: dict) -> str:
        """Assemble database URL from components if not provided."""
        if isinstance(v, str):
            return v
        
        return f"postgresql://{values.get('DB_USER')}:{values.get('DB_PASSWORD')}@{values.get('DB_HOST')}:{values.get('DB_PORT')}/{values.get('DB_NAME')}"
    
    @validator("ALLOWED_ORIGINS", pre=True)
    def parse_allowed_origins(cls, v):
        """Parse allowed origins from string or list."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v
    
    @validator("ALLOWED_HOSTS", pre=True)
    def parse_allowed_hosts(cls, v):
        """Parse allowed hosts from string or list."""
        if isinstance(v, str):
            return [host.strip() for host in v.split(",")]
        return v
    
    @validator("ALLOWED_FILE_TYPES", pre=True)
    def parse_allowed_file_types(cls, v):
        """Parse allowed file types from string or list."""
        if isinstance(v, str):
            return [ftype.strip() for ftype in v.split(",")]
        return v
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Environment-specific settings
def get_environment_settings() -> dict:
    """Get environment-specific settings."""
    env = os.getenv("ENVIRONMENT", "production").lower()
    
    if env == "development":
        return {
            "DEBUG": True,
            "LOG_LEVEL": "DEBUG",
            "ALLOWED_ORIGINS": ["http://localhost:3000", "http://localhost:8080", "http://127.0.0.1:3000"],
            "ALLOWED_HOSTS": ["localhost", "127.0.0.1", "*"],
            "ENABLE_METRICS": True,
        }
    elif env == "staging":
        return {
            "DEBUG": False,
            "LOG_LEVEL": "INFO",
            "ALLOWED_ORIGINS": ["https://staging.ethiopianmedical.com"],
            "ALLOWED_HOSTS": ["staging.ethiopianmedical.com"],
            "ENABLE_METRICS": True,
        }
    else:  # production
        return {
            "DEBUG": False,
            "LOG_LEVEL": "WARNING",
            "ALLOWED_ORIGINS": ["https://ethiopianmedical.com"],
            "ALLOWED_HOSTS": ["ethiopianmedical.com"],
            "ENABLE_METRICS": True,
        }


# Database configuration
def get_database_config() -> dict:
    """Get database configuration."""
    settings = get_settings()
    
    return {
        "host": settings.DB_HOST,
        "port": settings.DB_PORT,
        "database": settings.DB_NAME,
        "user": settings.DB_USER,
        "password": settings.DB_PASSWORD,
        "pool_size": settings.DB_POOL_SIZE,
        "max_overflow": settings.DB_MAX_OVERFLOW,
        "pool_timeout": settings.DB_POOL_TIMEOUT,
    }


# Security configuration
def get_security_config() -> dict:
    """Get security configuration."""
    settings = get_settings()
    
    return {
        "secret_key": settings.SECRET_KEY,
        "algorithm": settings.ALGORITHM,
        "access_token_expire_minutes": settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        "api_key_header": settings.API_KEY_HEADER,
        "api_key": settings.API_KEY,
    }


# CORS configuration
def get_cors_config() -> dict:
    """Get CORS configuration."""
    settings = get_settings()
    
    return {
        "allow_origins": settings.ALLOWED_ORIGINS,
        "allow_credentials": True,
        "allow_methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "allow_headers": ["*"],
    }


# Rate limiting configuration
def get_rate_limit_config() -> dict:
    """Get rate limiting configuration."""
    settings = get_settings()
    
    return {
        "per_hour": settings.RATE_LIMIT_PER_HOUR,
        "per_minute": settings.RATE_LIMIT_PER_MINUTE,
    }


# Logging configuration
def get_logging_config() -> dict:
    """Get logging configuration."""
    settings = get_settings()
    
    return {
        "level": settings.LOG_LEVEL,
        "format": settings.LOG_FORMAT,
        "file": settings.LOG_FILE,
    }


# Cache configuration
def get_cache_config() -> dict:
    """Get cache configuration."""
    settings = get_settings()
    
    return {
        "redis_url": settings.REDIS_URL,
        "ttl": settings.CACHE_TTL,
        "enabled": bool(settings.REDIS_URL),
    }


# File storage configuration
def get_file_storage_config() -> dict:
    """Get file storage configuration."""
    settings = get_settings()
    
    return {
        "upload_dir": settings.UPLOAD_DIR,
        "max_file_size": settings.MAX_FILE_SIZE,
        "allowed_types": settings.ALLOWED_FILE_TYPES,
    }
