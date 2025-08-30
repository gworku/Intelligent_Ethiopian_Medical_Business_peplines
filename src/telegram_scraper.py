"""
Telegram Channel Scraper for Ethiopian Medical Business Analytics Platform

This module provides functionality to scrape messages and media from Telegram channels
related to Ethiopian medical businesses, with robust error handling and logging.
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, asdict
import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from telethon import TelegramClient
from telethon.errors import (
    FloodWaitError, 
    ChannelPrivateError, 
    ChatAdminRequiredError,
    SessionPasswordNeededError
)
from telethon.tl.types import MessageMediaPhoto, MessageMediaDocument
from telethon.tl.functions.messages import GetHistoryRequest
import structlog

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


@dataclass
class ScrapingConfig:
    """Configuration for Telegram scraping operations."""
    api_id: str
    api_hash: str
    phone_number: str
    session_name: str = "ethiopian_medical_scraper"
    data_lake_path: Path = Path("data/raw/telegram_messages")
    max_messages_per_channel: int = 1000
    rate_limit_delay: int = 1
    retry_attempts: int = 3
    retry_delay: int = 5


@dataclass
class MessageData:
    """Structured message data for storage."""
    message_id: int
    date: str
    text: str
    sender_id: Optional[int]
    views: int
    forwards: int
    media_path: Optional[str]
    channel_name: str
    message_type: str
    reply_to: Optional[int]
    edit_date: Optional[str]
    raw_data: Dict[str, Any]


class TelegramScraper:
    """Main scraper class for Telegram channels."""
    
    def __init__(self, config: ScrapingConfig):
        self.config = config
        self.client: Optional[TelegramClient] = None
        self.setup_data_lake()
    
    def setup_data_lake(self) -> None:
        """Create data lake directory structure."""
        self.config.data_lake_path.mkdir(parents=True, exist_ok=True)
        logger.info("Data lake directory setup complete", path=str(self.config.data_lake_path))
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.disconnect()
    
    async def connect(self) -> None:
        """Initialize and connect Telegram client."""
        try:
            self.client = TelegramClient(
                self.config.session_name,
                self.config.api_id,
                self.config.api_hash
            )
            await self.client.start(phone=self.config.phone_number)
            logger.info("Telegram client connected successfully")
        except SessionPasswordNeededError:
            logger.error("Two-factor authentication required. Please run the script again.")
            raise
        except Exception as e:
            logger.error("Failed to connect to Telegram", error=str(e))
            raise
    
    async def disconnect(self) -> None:
        """Disconnect Telegram client."""
        if self.client:
            await self.client.disconnect()
            logger.info("Telegram client disconnected")
    
    async def scrape_channel(
        self, 
        channel_url: str, 
        days_back: int = 30
    ) -> Optional[List[MessageData]]:
        """Scrape messages from a specific channel."""
        try:
            # Normalize channel identifier
            channel_name = self._normalize_channel_name(channel_url)
            logger.info("Processing channel", channel=channel_name)
            
            # Resolve channel entity
            channel = await self.client.get_entity(channel_url)
            
            # Calculate date range
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days_back)
            
            # Create output directory
            current_date = datetime.now().strftime('%Y-%m-%d')
            output_dir = self.config.data_lake_path / current_date / channel_name
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Scrape messages
            messages_data = await self._scrape_messages(
                channel, channel_name, output_dir, start_date, end_date
            )
            
            if messages_data:
                # Save to JSON
                await self._save_messages_json(messages_data, output_dir)
                logger.info(
                    "Channel scraping completed",
                    channel=channel_name,
                    message_count=len(messages_data)
                )
                return messages_data
            else:
                logger.warning("No messages found for channel", channel=channel_name)
                return None
                
        except ChannelPrivateError:
            logger.error("Channel is private", channel=channel_url)
        except ChatAdminRequiredError:
            logger.error("Admin access required for channel", channel=channel_url)
        except Exception as e:
            logger.error("Error processing channel", channel=channel_url, error=str(e))
        
        return None
    
    async def _scrape_messages(
        self, 
        channel, 
        channel_name: str, 
        output_dir: Path,
        start_date: datetime,
        end_date: datetime
    ) -> List[MessageData]:
        """Scrape messages from channel within date range."""
        messages_data = []
        
        try:
            async for message in self.client.iter_messages(
                channel,
                limit=self.config.max_messages_per_channel,
                offset_date=end_date
            ):
                # Check if message is within date range
                if message.date < start_date:
                    break
                
                try:
                    msg_data = await self._process_message(message, channel_name, output_dir)
                    if msg_data:
                        messages_data.append(msg_data)
                        
                    # Rate limiting
                    await asyncio.sleep(self.config.rate_limit_delay)
                    
                except Exception as e:
                    logger.error(
                        "Error processing message",
                        message_id=message.id,
                        channel=channel_name,
                        error=str(e)
                    )
                    continue
                    
        except FloodWaitError as e:
            wait_time = e.seconds
            logger.warning(f"Rate limited, waiting {wait_time} seconds")
            await asyncio.sleep(wait_time)
        
        return messages_data
    
    async def _process_message(
        self, 
        message, 
        channel_name: str, 
        output_dir: Path
    ) -> Optional[MessageData]:
        """Process individual message and extract data."""
        try:
            # Download media if present
            media_path = None
            if message.media:
                media_path = await self._download_media(message, output_dir)
            
            # Create message data structure
            msg_data = MessageData(
                message_id=message.id,
                date=message.date.isoformat(),
                text=message.text or "",
                sender_id=getattr(message.sender_id, 'user_id', None) if message.sender_id else None,
                views=getattr(message, 'views', 0) or 0,
                forwards=getattr(message, 'forwards', 0) or 0,
                media_path=media_path,
                channel_name=channel_name,
                message_type=self._get_message_type(message),
                reply_to=message.reply_to.reply_to_msg_id if message.reply_to else None,
                edit_date=message.edit_date.isoformat() if message.edit_date else None,
                raw_data=self._extract_raw_data(message)
            )
            
            return msg_data
            
        except Exception as e:
            logger.error(
                "Error processing message",
                message_id=message.id,
                channel=channel_name,
                error=str(e)
            )
            return None
    
    async def _download_media(self, message, output_dir: Path) -> Optional[str]:
        """Download media from message."""
        try:
            if isinstance(message.media, (MessageMediaPhoto, MessageMediaDocument)):
                file_extension = self._get_file_extension(message.media)
                media_filename = f"media_{message.id}{file_extension}"
                media_path = output_dir / media_filename
                
                await message.download_media(file=str(media_path))
                logger.debug(
                    "Media downloaded successfully",
                    message_id=message.id,
                    media_path=str(media_path)
                )
                return str(media_path)
        except Exception as e:
            logger.error(
                "Error downloading media",
                message_id=message.id,
                error=str(e)
            )
        
        return None
    
    def _get_file_extension(self, media) -> str:
        """Get file extension from media."""
        if hasattr(media, 'document') and media.document:
            mime_type = media.document.mime_type
            if mime_type:
                if 'image' in mime_type:
                    return '.jpg'
                elif 'video' in mime_type:
                    return '.mp4'
                elif 'audio' in mime_type:
                    return '.mp3'
        return '.bin'
    
    def _get_message_type(self, message) -> str:
        """Determine message type."""
        if message.media:
            if isinstance(message.media, MessageMediaPhoto):
                return 'photo'
            elif isinstance(message.media, MessageMediaDocument):
                return 'document'
            else:
                return 'media'
        return 'text'
    
    def _extract_raw_data(self, message) -> Dict[str, Any]:
        """Extract raw message data for debugging."""
        return {
            'raw_id': message.id,
            'raw_date': message.date.isoformat() if message.date else None,
            'raw_sender': str(message.sender_id) if message.sender_id else None,
            'raw_views': getattr(message, 'views', None),
            'raw_forwards': getattr(message, 'forwards', None),
            'raw_reply_to': str(message.reply_to) if message.reply_to else None,
            'raw_edit_date': message.edit_date.isoformat() if message.edit_date else None,
        }
    
    def _normalize_channel_name(self, channel_url: str) -> str:
        """Normalize channel URL to name."""
        if 't.me/' in channel_url:
            return channel_url.split('/')[-1]
        elif channel_url.startswith('@'):
            return channel_url[1:]
        return channel_url
    
    async def _save_messages_json(
        self, 
        messages: List[MessageData], 
        output_dir: Path
    ) -> None:
        """Save messages to JSON file."""
        try:
            output_file = output_dir / 'messages.json'
            
            # Convert to serializable format
            serializable_messages = []
            for msg in messages:
                msg_dict = asdict(msg)
                # Convert Path objects to strings
                if msg_dict.get('media_path'):
                    msg_dict['media_path'] = str(msg_dict['media_path'])
                serializable_messages.append(msg_dict)
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(serializable_messages, f, ensure_ascii=False, indent=2)
            
            logger.info(
                "Messages saved to JSON",
                file_path=str(output_file),
                message_count=len(messages)
            )
            
        except Exception as e:
            logger.error("Error saving messages to JSON", error=str(e))
    
    async def scrape_multiple_channels(
        self, 
        channels: List[str], 
        days_back: int = 30
    ) -> Dict[str, List[MessageData]]:
        """Scrape multiple channels concurrently."""
        results = {}
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task("Scraping channels...", total=len(channels))
            
            for channel_url in channels:
                progress.update(task, description=f"Processing {channel_url}")
                
                messages = await self.scrape_channel(channel_url, days_back)
                if messages:
                    results[channel_url] = messages
                
                progress.advance(task)
        
        return results


def load_config_from_env() -> ScrapingConfig:
    """Load configuration from environment variables."""
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    return ScrapingConfig(
        api_id=os.getenv('TELEGRAM_API_ID'),
        api_hash=os.getenv('TELEGRAM_API_HASH'),
        phone_number=os.getenv('TELEGRAM_PHONE_NUMBER'),
        session_name=os.getenv('TELEGRAM_SESSION_NAME', 'ethiopian_medical_scraper'),
        data_lake_path=Path(os.getenv('DATA_LAKE_PATH', 'data/raw/telegram_messages')),
        max_messages_per_channel=int(os.getenv('MAX_MESSAGES_PER_CHANNEL', '1000')),
        rate_limit_delay=float(os.getenv('RATE_LIMIT_DELAY', '1.0')),
        retry_attempts=int(os.getenv('RETRY_ATTEMPTS', '3')),
        retry_delay=int(os.getenv('RETRY_DELAY', '5'))
    )


@click.command()
@click.option('--channels', '-c', multiple=True, help='Telegram channel URLs to scrape')
@click.option('--days-back', '-d', default=30, help='Number of days to look back')
@click.option('--config-file', '-f', type=click.Path(exists=True), help='Configuration file path')
@click.option('--verbose', '-v', is_flag=True, help='Enable verbose logging')
def main(channels: tuple, days_back: int, config_file: str, verbose: bool):
    """Main CLI entry point for Telegram scraper."""
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    if not channels:
        console.print("[red]Error: No channels specified. Use --channels option.[/red]")
        return
    
    try:
        config = load_config_from_env()
        
        # Validate configuration
        if not all([config.api_id, config.api_hash, config.phone_number]):
            console.print("[red]Error: Missing required environment variables[/red]")
            console.print("Please set: TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE_NUMBER")
            return
        
        asyncio.run(run_scraper(config, list(channels), days_back))
        
    except Exception as e:
        console.print(f"[red]Fatal error: {str(e)}[/red]")
        logger.error("Fatal error in main", error=str(e))


async def run_scraper(config: ScrapingConfig, channels: List[str], days_back: int):
    """Run the scraper with given configuration."""
    async with TelegramScraper(config) as scraper:
        console.print(f"[green]Starting to scrape {len(channels)} channels...[/green]")
        
        results = await scraper.scrape_multiple_channels(channels, days_back)
        
        # Display results
        display_results(results)


def display_results(results: Dict[str, List[MessageData]]):
    """Display scraping results in a formatted table."""
    table = Table(title="Scraping Results")
    table.add_column("Channel", style="cyan")
    table.add_column("Messages", style="green")
    table.add_column("Media Files", style="yellow")
    table.add_column("Status", style="blue")
    
    for channel, messages in results.items():
        media_count = sum(1 for msg in messages if msg.media_path)
        table.add_row(
            channel,
            str(len(messages)),
            str(media_count),
            "✅ Success"
        )
    
    console.print(table)


if __name__ == "__main__":
    main() 


# for displaying some of the message
def print_messages_from_data_lake(data_lake_path=
                                  'F:/Intelligent_Ethiopian_Medical_Business_peplines-/data/raw/telegram_messages'):
    """
    Reads and prints a sample of messages from the data lake.

    Args:
        data_lake_path (str): Base path for data lake storage
    """
    DATA_LAKE_PATH = Path(data_lake_path)

    if not DATA_LAKE_PATH.exists():
        print(f"Data lake path not found: {data_lake_path}")
        return

    print(f"Looking for message files in: {data_lake_path}")
    # Find all messages.json files within the data lake structure
    message_files = list(DATA_LAKE_PATH.rglob('messages.json'))

    if not message_files:
        print("No 'messages.json' files found in the data lake.")
        return

    print(f"Found {len(message_files)} message files.")

    for msg_file in message_files:
        try:
            with open(msg_file, 'r', encoding='utf-8') as f:
                messages = json.load(f)
                print(f"\n--- Messages from {msg_file} ---")
                # Print a sample of messages
                for i, msg in enumerate(messages[:5]): # Print first 5 messages
                    print(f"  Message ID: {msg['message_id']}")
                    print(f"  Date: {msg['date']}")
                    print(f"  Text: {msg['text'][:100]}...")
                    print("-" * 20)
                if len(messages) > 5:
                    print(f"  ... and {len(messages) - 5} more messages.")

        except Exception as e:
            print(f"Error reading file {msg_file}: {str(e)}")
