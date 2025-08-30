"""
Database configuration and connection management for Ethiopian Medical Business Analytics Platform

This module provides database connection setup, session management, and connection pooling
for the FastAPI application.
"""

import logging
from contextlib import contextmanager
from typing import Generator, Optional
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError, DisconnectionError
from sqlalchemy.orm import sessionmaker, Session, scoped_session
from sqlalchemy.pool import QueuePool
import structlog

from .config import get_settings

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

# Global variables
engine: Optional[Engine] = None
SessionLocal: Optional[sessionmaker] = None
scoped_session_local: Optional[scoped_session] = None


def init_db() -> None:
    """Initialize database connection and session factory."""
    global engine, SessionLocal, scoped_session_local
    
    try:
        settings = get_settings()
        
        # Create database engine with connection pooling
        engine = create_engine(
            settings.DATABASE_URL,
            poolclass=QueuePool,
            pool_size=settings.DB_POOL_SIZE,
            max_overflow=settings.DB_MAX_OVERFLOW,
            pool_timeout=settings.DB_POOL_TIMEOUT,
            pool_pre_ping=True,  # Enable connection health checks
            pool_recycle=3600,   # Recycle connections every hour
            echo=settings.DEBUG,  # SQL logging in debug mode
            future=True,          # Use SQLAlchemy 2.0 style
        )
        
        # Create session factory
        SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=engine,
            expire_on_commit=False,
        )
        
        # Create scoped session for thread safety
        scoped_session_local = scoped_session(SessionLocal)
        
        # Test database connection
        test_connection()
        
        logger.info(
            "Database initialized successfully",
            pool_size=settings.DB_POOL_SIZE,
            max_overflow=settings.DB_MAX_OVERFLOW
        )
        
    except Exception as e:
        logger.error("Failed to initialize database", error=str(e))
        raise


def test_connection() -> bool:
    """Test database connection."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Database connection test successful")
        return True
    except Exception as e:
        logger.error("Database connection test failed", error=str(e))
        return False


def get_db() -> Generator[Session, None, None]:
    """Get database session."""
    if not SessionLocal:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    
    db = SessionLocal()
    try:
        yield db
    except SQLAlchemyError as e:
        logger.error("Database session error", error=str(e))
        db.rollback()
        raise
    except Exception as e:
        logger.error("Unexpected error in database session", error=str(e))
        db.rollback()
        raise
    finally:
        db.close()


def get_scoped_db() -> Session:
    """Get scoped database session."""
    if not scoped_session_local:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    
    return scoped_session_local()


@contextmanager
def get_db_context():
    """Context manager for database sessions."""
    db = get_scoped_db()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def close_db() -> None:
    """Close database connections and dispose engine."""
    global engine, SessionLocal, scoped_session_local
    
    try:
        if scoped_session_local:
            scoped_session_local.remove()
            scoped_session_local = None
        
        if SessionLocal:
            SessionLocal.close_all()
            SessionLocal = None
        
        if engine:
            engine.dispose()
            engine = None
        
        logger.info("Database connections closed successfully")
        
    except Exception as e:
        logger.error("Error closing database connections", error=str(e))


# Database event listeners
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


@event.listens_for(Engine, "before_cursor_execute")
def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    """Log SQL queries in debug mode."""
    if get_settings().DEBUG:
        logger.debug(
            "SQL Query",
            statement=statement,
            parameters=parameters,
            executemany=executemany
        )


@event.listens_for(Engine, "after_cursor_execute")
def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    """Log query execution time in debug mode."""
    if get_settings().DEBUG and hasattr(context, '_query_start_time'):
        total = time.time() - context._query_start_time
        logger.debug(
            "SQL Query executed",
            execution_time=total,
            statement=statement[:100] + "..." if len(statement) > 100 else statement
        )


@event.listens_for(Engine, "begin")
def begin(conn):
    """Log transaction begin."""
    logger.debug("Database transaction began")


@event.listens_for(Engine, "commit")
def commit(conn):
    """Log transaction commit."""
    logger.debug("Database transaction committed")


@event.listens_for(Engine, "rollback")
def rollback(conn):
    """Log transaction rollback."""
    logger.warning("Database transaction rolled back")


# Connection health check
def check_connection_health() -> dict:
    """Check database connection health."""
    try:
        if not engine:
            return {"status": "not_initialized", "error": "Database not initialized"}
        
        # Test basic connection
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1 as test"))
            test_value = result.scalar()
            
            if test_value == 1:
                # Check connection pool status
                pool = engine.pool
                pool_status = {
                    "checked_in": pool.checkedin(),
                    "checked_out": pool.checkedout(),
                    "overflow": pool.overflow(),
                    "size": pool.size(),
                }
                
                return {
                    "status": "healthy",
                    "pool_status": pool_status,
                    "timestamp": datetime.now().isoformat()
                }
            else:
                return {"status": "unhealthy", "error": "Connection test failed"}
                
    except Exception as e:
        logger.error("Connection health check failed", error=str(e))
        return {"status": "unhealthy", "error": str(e)}


# Database migration helpers
def run_migrations() -> bool:
    """Run database migrations."""
    try:
        # This would typically use Alembic
        # For now, we'll just create tables if they don't exist
        from .models import Base
        
        if engine:
            Base.metadata.create_all(bind=engine)
            logger.info("Database migrations completed")
            return True
        else:
            logger.error("Cannot run migrations: database not initialized")
            return False
            
    except Exception as e:
        logger.error("Database migration failed", error=str(e))
        return False


def reset_database() -> bool:
    """Reset database (drop all tables and recreate)."""
    try:
        if not engine:
            logger.error("Cannot reset database: database not initialized")
            return False
        
        from .models import Base
        
        # Drop all tables
        Base.metadata.drop_all(bind=engine)
        logger.info("All tables dropped")
        
        # Recreate all tables
        Base.metadata.create_all(bind=engine)
        logger.info("All tables recreated")
        
        return True
        
    except Exception as e:
        logger.error("Database reset failed", error=str(e))
        return False


# Performance monitoring
def get_database_stats() -> dict:
    """Get database performance statistics."""
    try:
        if not engine:
            return {"error": "Database not initialized"}
        
        pool = engine.pool
        stats = {
            "pool_size": pool.size(),
            "checked_in": pool.checkedin(),
            "checked_out": pool.checkedout(),
            "overflow": pool.overflow(),
            "invalid": pool.invalid(),
        }
        
        # Get database-specific stats
        with engine.connect() as conn:
            # PostgreSQL specific stats
            if "postgresql" in str(engine.url):
                result = conn.execute(text("""
                    SELECT 
                        schemaname,
                        tablename,
                        n_tup_ins as inserts,
                        n_tup_upd as updates,
                        n_tup_del as deletes,
                        n_live_tup as live_tuples,
                        n_dead_tup as dead_tuples
                    FROM pg_stat_user_tables
                    ORDER BY n_live_tup DESC
                    LIMIT 10
                """))
                stats["table_stats"] = [dict(row) for row in result]
        
        return stats
        
    except Exception as e:
        logger.error("Error getting database stats", error=str(e))
        return {"error": str(e)}


# Import time for event listeners
import time
from datetime import datetime
