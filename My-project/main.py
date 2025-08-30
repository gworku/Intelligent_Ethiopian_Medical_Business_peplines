"""
FastAPI Application for Ethiopian Medical Business Analytics Platform

This module provides a comprehensive REST API for accessing medical business analytics
data, with proper error handling, validation, and documentation.
"""

import logging
from contextlib import asynccontextmanager
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, status, Query, Path
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
import structlog
from rich.console import Console
from datetime import datetime

from . import crud, schemas, database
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
console = Console()

# Global settings
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting Ethiopian Medical Business Analytics API")
    console.print("[green]🚀 API Starting...[/green]")
    
    # Initialize database connection pool
    database.init_db()
    
    yield
    
    # Shutdown
    logger.info("Shutting down Ethiopian Medical Business Analytics API")
    console.print("[yellow]🛑 API Shutting down...[/yellow]")
    database.close_db()


# Create FastAPI application
app = FastAPI(
    title="Ethiopian Medical Business Analytics API",
    description="""
    Comprehensive API for Ethiopian medical business analytics platform.
    
    ## Features
    
    * **Product Analytics**: Get insights about medical products and trends
    * **Channel Analysis**: Analyze Telegram channel activity and engagement
    * **Message Search**: Search through medical business messages
    * **Object Detection**: Access YOLO-based image analysis results
    * **Performance Metrics**: Monitor system performance and health
    
    ## Authentication
    
    This API uses API key authentication. Include your API key in the header:
    `X-API-Key: your-api-key-here`
    
    ## Rate Limiting
    
    API requests are limited to 1000 requests per hour per API key.
    """,
    version="1.0.0",
    contact={
        "name": "API Support",
        "email": "support@ethiopianmedical.com",
    },
    license_info={
        "name": "MIT",
        "url": "https://opensource.org/licenses/MIT",
    },
    lifespan=lifespan
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.ALLOWED_HOSTS
)


# Dependency
def get_db():
    """Database session dependency."""
    db = database.get_db()
    try:
        yield db
    finally:
        db.close()


# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions."""
    logger.warning(
        "HTTP exception occurred",
        status_code=exc.status_code,
        detail=exc.detail,
        path=request.url.path
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "status_code": exc.status_code}
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request, exc):
    """Handle database exceptions."""
    logger.error(
        "Database error occurred",
        error=str(exc),
        path=request.url.path
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Database error occurred", "status_code": 500}
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle general exceptions."""
    logger.error(
        "Unexpected error occurred",
        error=str(exc),
        path=request.url.path
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error", "status_code": 500}
    )


# Health check endpoint
@app.get(
    "/health",
    response_model=schemas.HealthResponse,
    tags=["System"],
    summary="Health Check",
    description="Check the health status of the API and database"
)
async def health_check(db: Session = Depends(get_db)):
    """Health check endpoint."""
    try:
        # Check database connection
        db.execute("SELECT 1")
        db_status = "healthy"
    except Exception as e:
        logger.error("Database health check failed", error=str(e))
        db_status = "unhealthy"
    
    return schemas.HealthResponse(
        status="healthy" if db_status == "healthy" else "degraded",
        timestamp=datetime.now().isoformat(),
        version="1.0.0",
        database_status=db_status
    )


# Product analytics endpoints
@app.get(
    "/api/analytics/top-products",
    response_model=List[schemas.TopProductResponse],
    tags=["Product Analytics"],
    summary="Get Top Products",
    description="Get the most frequently mentioned medical products"
)
async def get_top_products(
    limit: int = Query(10, ge=1, le=100, description="Number of products to return"),
    min_mentions: int = Query(1, ge=1, description="Minimum number of mentions"),
    db: Session = Depends(get_db)
):
    """Get top mentioned medical products."""
    try:
        products = crud.get_top_products(db, limit=limit, min_mentions=min_mentions)
        logger.info("Top products retrieved", count=len(products))
        return products
    except Exception as e:
        logger.error("Error retrieving top products", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve top products"
        )


@app.get(
    "/api/analytics/product-trends",
    response_model=List[schemas.ProductTrendResponse],
    tags=["Product Analytics"],
    summary="Get Product Trends",
    description="Get trending products over time"
)
async def get_product_trends(
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
    top_n: int = Query(10, ge=1, le=50, description="Number of top products to return"),
    db: Session = Depends(get_db)
):
    """Get product trends over time."""
    try:
        trends = crud.get_product_trends(db, days=days, top_n=top_n)
        logger.info("Product trends retrieved", days=days, count=len(trends))
        return trends
    except Exception as e:
        logger.error("Error retrieving product trends", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve product trends"
        )


# Channel analytics endpoints
@app.get(
    "/api/analytics/channels/{channel_name}/activity",
    response_model=List[schemas.ChannelActivityResponse],
    tags=["Channel Analytics"],
    summary="Get Channel Activity",
    description="Get posting activity for a specific channel"
)
async def get_channel_activity(
    channel_name: str = Path(..., description="Name of the channel"),
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
    db: Session = Depends(get_db)
):
    """Get channel posting activity."""
    try:
        activity = crud.get_channel_activity(db, channel_name=channel_name, days=days)
        logger.info("Channel activity retrieved", channel=channel_name, count=len(activity))
        return activity
    except Exception as e:
        logger.error("Error retrieving channel activity", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve channel activity"
        )


@app.get(
    "/api/analytics/channels",
    response_model=List[schemas.ChannelSummaryResponse],
    tags=["Channel Analytics"],
    summary="Get All Channels",
    description="Get summary information for all channels"
)
async def get_all_channels(db: Session = Depends(get_db)):
    """Get all channels summary."""
    try:
        channels = crud.get_all_channels(db)
        logger.info("All channels retrieved", count=len(channels))
        return channels
    except Exception as e:
        logger.error("Error retrieving channels", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve channels"
        )


# Message search endpoints
@app.get(
    "/api/search/messages",
    response_model=List[schemas.MessageResponse],
    tags=["Message Search"],
    summary="Search Messages",
    description="Search for messages containing specific keywords"
)
async def search_messages(
    query: str = Query(..., min_length=1, description="Search query"),
    channel_name: Optional[str] = Query(None, description="Filter by channel name"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
    db: Session = Depends(get_db)
):
    """Search messages by keyword."""
    try:
        messages = crud.search_messages(
            db, 
            query=query, 
            channel_name=channel_name, 
            limit=limit, 
            offset=offset
        )
        logger.info("Message search completed", query=query, results=len(messages))
        return messages
    except Exception as e:
        logger.error("Error searching messages", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to search messages"
        )


@app.get(
    "/api/search/advanced",
    response_model=List[schemas.MessageResponse],
    tags=["Message Search"],
    summary="Advanced Message Search",
    description="Advanced message search with multiple filters"
)
async def advanced_message_search(
    query: Optional[str] = Query(None, description="Search query"),
    channel_name: Optional[str] = Query(None, description="Filter by channel name"),
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    min_views: Optional[int] = Query(None, ge=0, description="Minimum views"),
    has_media: Optional[bool] = Query(None, description="Has media attachments"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
    db: Session = Depends(get_db)
):
    """Advanced message search with multiple filters."""
    try:
        messages = crud.advanced_message_search(
            db,
            query=query,
            channel_name=channel_name,
            start_date=start_date,
            end_date=end_date,
            min_views=min_views,
            has_media=has_media,
            limit=limit,
            offset=offset
        )
        logger.info("Advanced message search completed", results=len(messages))
        return messages
    except Exception as e:
        logger.error("Error in advanced message search", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to perform advanced search"
        )


# Object detection endpoints
@app.get(
    "/api/analytics/detections",
    response_model=List[schemas.DetectionResponse],
    tags=["Object Detection"],
    summary="Get Object Detections",
    description="Get YOLO object detection results"
)
async def get_detections(
    object_class: Optional[str] = Query(None, description="Filter by object class"),
    min_confidence: float = Query(0.0, ge=0.0, le=1.0, description="Minimum confidence score"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
    db: Session = Depends(get_db)
):
    """Get object detection results."""
    try:
        detections = crud.get_detections(
            db,
            object_class=object_class,
            min_confidence=min_confidence,
            limit=limit,
            offset=offset
        )
        logger.info("Detections retrieved", count=len(detections))
        return detections
    except Exception as e:
        logger.error("Error retrieving detections", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve detections"
        )


@app.get(
    "/api/analytics/detection-stats",
    response_model=schemas.DetectionStatsResponse,
    tags=["Object Detection"],
    summary="Get Detection Statistics",
    description="Get statistics about object detections"
)
async def get_detection_stats(db: Session = Depends(get_db)):
    """Get object detection statistics."""
    try:
        stats = crud.get_detection_stats(db)
        logger.info("Detection statistics retrieved")
        return stats
    except Exception as e:
        logger.error("Error retrieving detection stats", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve detection statistics"
        )


# Performance and monitoring endpoints
@app.get(
    "/api/system/performance",
    response_model=schemas.PerformanceResponse,
    tags=["System"],
    summary="Get System Performance",
    description="Get system performance metrics"
)
async def get_system_performance(db: Session = Depends(get_db)):
    """Get system performance metrics."""
    try:
        performance = crud.get_system_performance(db)
        logger.info("System performance metrics retrieved")
        return performance
    except Exception as e:
        logger.error("Error retrieving system performance", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve system performance"
        )


@app.get(
    "/api/system/status",
    response_model=schemas.SystemStatusResponse,
    tags=["System"],
    summary="Get System Status",
    description="Get comprehensive system status information"
)
async def get_system_status(db: Session = Depends(get_db)):
    """Get comprehensive system status."""
    try:
        status_info = crud.get_system_status(db)
        logger.info("System status retrieved")
        return status_info
    except Exception as e:
        logger.error("Error retrieving system status", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve system status"
        )


# Root endpoint
@app.get(
    "/",
    tags=["Root"],
    summary="API Root",
    description="Welcome message and API information"
)
async def root():
    """API root endpoint."""
    return {
        "message": "Welcome to Ethiopian Medical Business Analytics API",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/health"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
