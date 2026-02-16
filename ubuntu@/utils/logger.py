"""
Logging configuration for the Discord Scam Detection Bot.
Provides structured logging with file and console handlers.
"""

import logging
import logging.handlers
from pathlib import Path
import coloredlogs


def setup_logging(config=None):
    """
    Set up logging with both file and console handlers.

    Args:
        config: Configuration object with logging settings.
                If None, uses default values.
    """
    # Import config here to avoid circular imports
    if config is None:
        from config.settings import config as default_config
        config = default_config

    # Create root logger
    logger = logging.getLogger()
    logger.setLevel(getattr(logging, config.LOG_LEVEL))

    # Clear any existing handlers
    logger.handlers.clear()

    # Create formatters
    detailed_formatter = logging.Formatter(
        fmt='%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    console_formatter = logging.Formatter(
        fmt='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%H:%M:%S'
    )

    # File handler with rotation
    log_file_path = Path(config.LOG_FILE)
    log_file_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = logging.handlers.RotatingFileHandler(
        filename=config.LOG_FILE,
        maxBytes=config.LOG_MAX_BYTES,
        backupCount=config.LOG_BACKUP_COUNT,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(detailed_formatter)
    logger.addHandler(file_handler)

    # Console handler with colored output
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, config.LOG_LEVEL))
    console_handler.setFormatter(console_formatter)

    # Apply coloredlogs to console handler
    coloredlogs.install(
        level=config.LOG_LEVEL,
        logger=logger,
        fmt='%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%H:%M:%S',
        level_styles={
            'debug': {'color': 'cyan'},
            'info': {'color': 'green'},
            'warning': {'color': 'yellow', 'bold': True},
            'error': {'color': 'red', 'bold': True},
            'critical': {'color': 'red', 'bold': True, 'background': 'white'}
        },
        field_styles={
            'asctime': {'color': 'white'},
            'levelname': {'color': 'white', 'bold': True}
        }
    )

    # Reduce noise from discord.py and other libraries
    logging.getLogger('discord').setLevel(logging.WARNING)
    logging.getLogger('discord.http').setLevel(logging.WARNING)
    logging.getLogger('aiohttp').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)

    logger.info(f"Logging initialized at {config.LOG_LEVEL} level")
    logger.debug(f"Log file: {config.LOG_FILE}")

    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for a specific module.

    Args:
        name: Name of the module (usually __name__)

    Returns:
        Logger instance
    """
    return logging.getLogger(name)
