"""
Main entry point for the Discord Scam Detection Bot.
"""

import asyncio
import sys

from config.settings import config
from utils.logger import setup_logging, get_logger
from database.db_manager import initialize_database
from bot.client import run_bot

# Set up logging
setup_logging()
logger = get_logger(__name__)


async def main():
    """Main function to initialize and run the bot."""
    try:
        logger.info("=" * 60)
        logger.info("Discord Scam Detection Bot Starting...")
        logger.info("=" * 60)

        # Log configuration (without sensitive data)
        logger.info(f"Configuration loaded:")
        logger.info(f"  - Confidence Threshold: {config.SCAM_CONFIDENCE_THRESHOLD}")
        logger.info(f"  - Monitoring Window: {config.MONITORING_WINDOW_HOURS} hours")
        logger.info(f"  - Max Messages to Check: {config.MAX_MESSAGES_TO_CHECK}")
        logger.info(f"  - Timeout Duration: {config.TIMEOUT_DURATION_MINUTES} minutes")
        logger.info(f"  - Max API Calls/Min: {config.MAX_API_CALLS_PER_MINUTE}")
        logger.info(f"  - Auto Delete Messages: {config.AUTO_DELETE_MESSAGES}")
        logger.info(f"  - Debug Mode: {config.DEBUG_MODE}")

        # Initialize database
        logger.info("Initializing database...")
        await initialize_database()
        logger.info("Database initialized successfully")

        # Get database stats
        from database.db_manager import get_database_stats
        stats = await get_database_stats()
        logger.info(f"Database stats: {stats}")

        # Test Hugging Face API connection (optional)
        if config.DEBUG_MODE:
            logger.info("Testing Hugging Face API connection...")
            from services.llm_service import get_llm_service
            llm_service = get_llm_service()
            api_test_success = await llm_service.test_connection()
            if not api_test_success:
                logger.warning(
                    "API connection test failed. The bot will continue but may "
                    "encounter errors when analyzing messages."
                )

        # Start the bot
        logger.info("Starting Discord bot...")
        await run_bot()

    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt, shutting down...")

    except Exception as e:
        logger.critical(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    try:
        # Run the async main function
        asyncio.run(main())

    except KeyboardInterrupt:
        logger.info("Bot stopped by user")

    except Exception as e:
        logger.critical(f"Unexpected error: {e}", exc_info=True)
        sys.exit(1)
