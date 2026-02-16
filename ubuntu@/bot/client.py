"""
Discord bot client setup and initialization.
"""

import signal
import asyncio
from typing import Optional

import discord
from discord.ext import commands

from config.settings import config
from utils.logger import get_logger

logger = get_logger(__name__)


def create_bot_client() -> discord.Client:
    """
    Create and configure the Discord bot client.

    Returns:
        Configured Discord client instance
    """
    # Set up intents
    intents = discord.Intents.default()
    intents.members = True           # To track member joins (REQUIRED)
    intents.message_content = True   # To read message content (REQUIRED)
    intents.guilds = True           # To access guild info
    intents.moderation = True       # To timeout users

    # Create client
    client = discord.Client(intents=intents)

    logger.info("Discord bot client created with required intents")

    return client


class BotClient:
    """
    Wrapper class for Discord bot with lifecycle management.
    """

    def __init__(self):
        """Initialize the bot client."""
        self.client: Optional[discord.Client] = None
        self.is_running = False
        self._shutdown_event = asyncio.Event()

    async def start(self):
        """Start the bot and handle graceful shutdown."""
        try:
            # Create client
            self.client = create_bot_client()

            # Import and register event handlers
            from bot import events
            events.register_handlers(self.client)

            logger.info("Starting Discord bot...")

            # Set up signal handlers for graceful shutdown
            loop = asyncio.get_event_loop()
            for sig in (signal.SIGTERM, signal.SIGINT):
                loop.add_signal_handler(
                    sig,
                    lambda: asyncio.create_task(self.shutdown())
                )

            # Start the bot
            self.is_running = True
            await self.client.start(config.DISCORD_BOT_TOKEN)

        except discord.LoginFailure:
            logger.error("Failed to login: Invalid Discord bot token")
            raise

        except Exception as e:
            logger.error(f"Failed to start bot: {e}")
            raise

    async def shutdown(self):
        """Gracefully shutdown the bot."""
        if not self.is_running:
            return

        logger.info("Shutting down bot...")
        self.is_running = False

        if self.client and not self.client.is_closed():
            await self.client.close()
            logger.info("Discord client closed")

        # Close database connection
        from database.db_manager import close_database
        await close_database()

        self._shutdown_event.set()
        logger.info("Bot shutdown complete")

    async def wait_until_stopped(self):
        """Wait until the bot is stopped."""
        await self._shutdown_event.wait()


async def run_bot():
    """
    Run the bot with proper lifecycle management.
    This is the main entry point for starting the bot.
    """
    bot = BotClient()

    try:
        await bot.start()
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    except Exception as e:
        logger.error(f"Bot crashed: {e}")
        raise
    finally:
        await bot.shutdown()
