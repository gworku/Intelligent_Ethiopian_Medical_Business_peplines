"""
SQLAlchemy database models for Ethiopian Medical Business Analytics Platform

This module defines the database schema and models for storing medical business data,
including messages, channels, detections, and analytics.
"""

from datetime import datetime
from typing import Optional, List
from sqlalchemy import (
    Column, Integer, String, DateTime, Float, Text, Boolean, 
    ForeignKey, Index, UniqueConstraint, CheckConstraint
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, validates
from sqlalchemy.dialects.postgresql import JSONB, UUID
import uuid

Base = declarative_base()


class TimestampMixin:
    """Mixin for timestamp fields."""
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class Channel(Base, TimestampMixin):
    """Telegram channel information."""
    __tablename__ = "dim_channels"
    
    id = Column(Integer, primary_key=True, index=True)
    channel_id = Column(String(255), unique=True, nullable=False, index=True)
    channel_name = Column(String(255), nullable=False, index=True)
    channel_username = Column(String(255), unique=True, nullable=True, index=True)
    channel_title = Column(String(500), nullable=True)
    channel_description = Column(Text, nullable=True)
    channel_type = Column(String(50), nullable=True)  # channel, supergroup, group
    member_count = Column(Integer, nullable=True)
    is_verified = Column(Boolean, default=False)
    is_scam = Column(Boolean, default=False)
    is_fake = Column(Boolean, default=False)
    language = Column(String(10), nullable=True)
    country = Column(String(100), nullable=True)
    
    # Relationships
    messages = relationship("Message", back_populates="channel")
    
    # Indexes
    __table_args__ = (
        Index('idx_channels_name_lower', 'channel_name'),
        Index('idx_channels_username_lower', 'channel_username'),
        Index('idx_channels_type_country', 'channel_type', 'country'),
    )
    
    @validates('channel_name')
    def validate_channel_name(self, key, value):
        """Validate channel name."""
        if not value or len(value.strip()) == 0:
            raise ValueError("Channel name cannot be empty")
        return value.strip()
    
    def __repr__(self):
        return f"<Channel(name='{self.channel_name}', username='{self.channel_username}')>"


class Message(Base, TimestampMixin):
    """Telegram message data."""
    __tablename__ = "fct_messages"
    
    id = Column(Integer, primary_key=True, index=True)
    message_id = Column(BigInteger, nullable=False, index=True)
    channel_id = Column(Integer, ForeignKey("dim_channels.id"), nullable=False, index=True)
    sender_id = Column(BigInteger, nullable=True, index=True)
    sender_type = Column(String(50), nullable=True)  # user, bot, channel
    
    # Message content
    text = Column(Text, nullable=True)
    message_type = Column(String(50), nullable=False, default='text')  # text, photo, video, document, etc.
    media_path = Column(String(1000), nullable=True)
    media_type = Column(String(50), nullable=True)
    media_size = Column(BigInteger, nullable=True)
    
    # Message metadata
    date = Column(DateTime, nullable=False, index=True)
    edit_date = Column(DateTime, nullable=True)
    reply_to_message_id = Column(BigInteger, nullable=True, index=True)
    forward_from_chat_id = Column(BigInteger, nullable=True)
    forward_from_message_id = Column(BigInteger, nullable=True)
    
    # Engagement metrics
    views = Column(Integer, default=0, index=True)
    forwards = Column(Integer, default=0, index=True)
    replies = Column(Integer, default=0, index=True)
    
    # Additional data
    raw_data = Column(JSONB, nullable=True)
    
    # Relationships
    channel = relationship("Channel", back_populates="messages")
    detections = relationship("ImageDetection", back_populates="message")
    
    # Indexes
    __table_args__ = (
        Index('idx_messages_channel_date', 'channel_id', 'date'),
        Index('idx_messages_sender_date', 'sender_id', 'date'),
        Index('idx_messages_type_date', 'message_type', 'date'),
        Index('idx_messages_views_date', 'views', 'date'),
        Index('idx_messages_text_gin', 'text', postgresql_using='gin'),
        Index('idx_messages_raw_data_gin', 'raw_data', postgresql_using='gin'),
        UniqueConstraint('channel_id', 'message_id', name='uq_channel_message'),
    )
    
    @validates('text')
    def validate_text(self, key, value):
        """Validate message text."""
        if value is not None and len(value) > 65535:
            raise ValueError("Message text too long")
        return value
    
    @validates('views', 'forwards', 'replies')
    def validate_positive_integers(self, key, value):
        """Validate positive integers."""
        if value is not None and value < 0:
            raise ValueError(f"{key} must be non-negative")
        return value
    
    def __repr__(self):
        return f"<Message(id={self.message_id}, channel='{self.channel.channel_name if self.channel else 'Unknown'}', text='{self.text[:50] if self.text else 'No text'}...')>"


class ImageDetection(Base, TimestampMixin):
    """YOLO object detection results."""
    __tablename__ = "fct_image_detections"
    
    id = Column(Integer, primary_key=True, index=True)
    message_id = Column(Integer, ForeignKey("fct_messages.id"), nullable=True, index=True)
    image_path = Column(String(1000), nullable=False, index=True)
    
    # Detection results
    detected_object_class = Column(String(255), nullable=False, index=True)
    confidence_score = Column(Float, nullable=False, index=True)
    
    # Bounding box coordinates
    bbox_x1 = Column(Float, nullable=True)
    bbox_y1 = Column(Float, nullable=True)
    bbox_x2 = Column(Float, nullable=True)
    bbox_y2 = Column(Float, nullable=True)
    
    # Model information
    model_version = Column(String(100), nullable=True)
    model_name = Column(String(100), nullable=True)
    
    # Processing metadata
    processing_time = Column(Float, nullable=True)  # seconds
    image_width = Column(Integer, nullable=True)
    image_height = Column(Integer, nullable=True)
    
    # Additional data
    detection_metadata = Column(JSONB, nullable=True)
    
    # Relationships
    message = relationship("Message", back_populates="detections")
    
    # Indexes
    __table_args__ = (
        Index('idx_detections_class_confidence', 'detected_object_class', 'confidence_score'),
        Index('idx_detections_image_path', 'image_path'),
        Index('idx_detections_bbox', 'bbox_x1', 'bbox_y1', 'bbox_x2', 'bbox_y2'),
        Index('idx_detections_metadata_gin', 'detection_metadata', postgresql_using='gin'),
        CheckConstraint('confidence_score >= 0.0 AND confidence_score <= 1.0', name='chk_confidence_range'),
    )
    
    @validates('confidence_score')
    def validate_confidence_score(self, key, value):
        """Validate confidence score range."""
        if not (0.0 <= value <= 1.0):
            raise ValueError("Confidence score must be between 0.0 and 1.0")
        return value
    
    @validates('bbox_x1', 'bbox_y1', 'bbox_x2', 'bbox_y2')
    def validate_bbox_coordinates(self, key, value):
        """Validate bounding box coordinates."""
        if value is not None and value < 0:
            raise ValueError(f"Bounding box coordinate {key} must be non-negative")
        return value
    
    def __repr__(self):
        return f"<ImageDetection(class='{self.detected_object_class}', confidence={self.confidence_score:.3f})>"


class Product(Base, TimestampMixin):
    """Medical product information extracted from messages."""
    __tablename__ = "dim_products"
    
    id = Column(Integer, primary_key=True, index=True)
    product_name = Column(String(500), nullable=False, index=True)
    product_name_normalized = Column(String(500), nullable=False, index=True)
    
    # Product classification
    product_category = Column(String(255), nullable=True, index=True)
    product_type = Column(String(255), nullable=True, index=True)
    active_ingredient = Column(String(255), nullable=True, index=True)
    
    # Product details
    dosage_form = Column(String(255), nullable=True)  # tablet, capsule, syrup, etc.
    strength = Column(String(255), nullable=True)     # 500mg, 10ml, etc.
    manufacturer = Column(String(500), nullable=True)
    
    # Medical information
    prescription_required = Column(Boolean, nullable=True)
    drug_class = Column(String(255), nullable=True)
    therapeutic_class = Column(String(255), nullable=True)
    
    # Additional data
    product_metadata = Column(JSONB, nullable=True)
    
    # Indexes
    __table_args__ = (
        Index('idx_products_name_normalized', 'product_name_normalized'),
        Index('idx_products_category_type', 'product_category', 'product_type'),
        Index('idx_products_ingredient', 'active_ingredient'),
        Index('idx_products_metadata_gin', 'product_metadata', postgresql_using='gin'),
        UniqueConstraint('product_name_normalized', 'strength', 'manufacturer', name='uq_product_unique'),
    )
    
    @validates('product_name')
    def validate_product_name(self, key, value):
        """Validate product name."""
        if not value or len(value.strip()) == 0:
            raise ValueError("Product name cannot be empty")
        return value.strip()
    
    def __repr__(self):
        return f"<Product(name='{self.product_name}', category='{self.product_category}')>"


class ProductMention(Base, TimestampMixin):
    """Product mentions in messages."""
    __tablename__ = "fct_product_mentions"
    
    id = Column(Integer, primary_key=True, index=True)
    message_id = Column(Integer, ForeignKey("fct_messages.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("dim_products.id"), nullable=False, index=True)
    
    # Mention details
    mention_type = Column(String(50), nullable=False, default='explicit')  # explicit, implicit, inferred
    confidence_score = Column(Float, nullable=True)
    extraction_method = Column(String(100), nullable=True)  # keyword, nlp, ml
    
    # Context information
    context_before = Column(Text, nullable=True)
    context_after = Column(Text, nullable=True)
    sentence = Column(Text, nullable=True)
    
    # Additional data
    mention_metadata = Column(JSONB, nullable=True)
    
    # Relationships
    message = relationship("Message")
    product = relationship("Product")
    
    # Indexes
    __table_args__ = (
        Index('idx_product_mentions_message_product', 'message_id', 'product_id'),
        Index('idx_product_mentions_type_confidence', 'mention_type', 'confidence_score'),
        Index('idx_product_mentions_metadata_gin', 'mention_metadata', postgresql_using='gin'),
        UniqueConstraint('message_id', 'product_id', name='uq_message_product_mention'),
    )
    
    def __repr__(self):
        return f"<ProductMention(message_id={self.message_id}, product='{self.product.product_name if self.product else 'Unknown'}')>"


class AnalyticsEvent(Base, TimestampMixin):
    """Analytics events for tracking user interactions."""
    __tablename__ = "fct_analytics_events"
    
    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(100), nullable=False, index=True)
    event_name = Column(String(255), nullable=False, index=True)
    
    # Event data
    user_id = Column(String(255), nullable=True, index=True)
    session_id = Column(UUID(as_uuid=True), default=uuid.uuid4, nullable=False, index=True)
    
    # Event properties
    properties = Column(JSONB, nullable=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    
    # Source information
    source = Column(String(100), nullable=True)  # api, web, mobile
    user_agent = Column(Text, nullable=True)
    ip_address = Column(String(45), nullable=True)
    
    # Indexes
    __table_args__ = (
        Index('idx_analytics_events_type_name', 'event_type', 'event_name'),
        Index('idx_analytics_events_user_session', 'user_id', 'session_id'),
        Index('idx_analytics_events_timestamp', 'timestamp'),
        Index('idx_analytics_events_properties_gin', 'properties', postgresql_using='gin'),
    )
    
    def __repr__(self):
        return f"<AnalyticsEvent(type='{self.event_type}', name='{self.event_name}', user='{self.user_id}')>"


class SystemMetric(Base, TimestampMixin):
    """System performance and health metrics."""
    __tablename__ = "fct_system_metrics"
    
    id = Column(Integer, primary_key=True, index=True)
    metric_name = Column(String(255), nullable=False, index=True)
    metric_value = Column(Float, nullable=False)
    metric_unit = Column(String(50), nullable=True)
    
    # Metric categorization
    metric_category = Column(String(100), nullable=False, index=True)  # performance, health, business
    metric_type = Column(String(50), nullable=False, index=True)      # gauge, counter, histogram
    
    # Collection metadata
    collection_timestamp = Column(DateTime, nullable=False, index=True)
    collection_interval = Column(Integer, nullable=True)  # seconds
    
    # Additional data
    metric_metadata = Column(JSONB, nullable=True)
    
    # Indexes
    __table_args__ = (
        Index('idx_system_metrics_name_category', 'metric_name', 'metric_category'),
        Index('idx_system_metrics_timestamp', 'collection_timestamp'),
        Index('idx_system_metrics_value', 'metric_value'),
        Index('idx_system_metrics_metadata_gin', 'metric_metadata', postgresql_using='gin'),
    )
    
    def __repr__(self):
        return f"<SystemMetric(name='{self.metric_name}', value={self.metric_value}, unit='{self.metric_unit}')>"


# Import BigInteger for PostgreSQL compatibility
from sqlalchemy import BigInteger
