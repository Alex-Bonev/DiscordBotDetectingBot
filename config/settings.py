"""
Configuration management for the Discord Scam Detection Bot.
Loads and validates environment variables.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """Configuration class that loads and validates settings."""

    def __init__(self):
        # Discord Bot Configuration
        self.DISCORD_BOT_TOKEN = self._get_required("DISCORD_BOT_TOKEN")
        self.ADMIN_REVIEW_CHANNEL_ID = os.getenv("ADMIN_REVIEW_CHANNEL_ID")  # Optional - will be created if missing

        # Hugging Face API Configuration
        self.HUGGINGFACE_API_TOKEN = self._get_required("HUGGINGFACE_API_TOKEN")
        self.HUGGINGFACE_MODEL = os.getenv(
            "HUGGINGFACE_MODEL",
            "meta-llama/Llama-3.2-3B-Instruct"
        )

        # Rate Limiting
        self.MAX_API_CALLS_PER_MINUTE = int(os.getenv("MAX_API_CALLS_PER_MINUTE", "15"))
        self.API_TIMEOUT_SECONDS = int(os.getenv("API_TIMEOUT_SECONDS", "30"))

        # Scam Detection Settings
        self.SCAM_CONFIDENCE_THRESHOLD = float(os.getenv("SCAM_CONFIDENCE_THRESHOLD", "0.70"))
        self.MONITORING_WINDOW_HOURS = int(os.getenv("MONITORING_WINDOW_HOURS", "24"))
        self.MAX_MESSAGES_TO_CHECK = int(os.getenv("MAX_MESSAGES_TO_CHECK", "5"))

        # Moderation Settings
        self.TIMEOUT_DURATION_MINUTES = int(os.getenv("TIMEOUT_DURATION_MINUTES", "60"))
        self.AUTO_DELETE_MESSAGES = os.getenv("AUTO_DELETE_MESSAGES", "true").lower() == "true"
        self.NOTIFY_ADMINS = os.getenv("NOTIFY_ADMINS", "true").lower() == "true"

        # Database
        self.DATABASE_PATH = os.getenv("DATABASE_PATH", "data/bot_database.db")

        # Logging
        self.LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
        self.LOG_FILE = os.getenv("LOG_FILE", "logs/bot.log")
        self.LOG_MAX_BYTES = int(os.getenv("LOG_MAX_BYTES", str(10 * 1024 * 1024)))  # 10MB
        self.LOG_BACKUP_COUNT = int(os.getenv("LOG_BACKUP_COUNT", "5"))

        # Development
        self.DEBUG_MODE = os.getenv("DEBUG_MODE", "false").lower() == "true"

        # Validate configuration
        self._validate()

    def _get_required(self, key: str) -> str:
        """Get a required environment variable or raise an error."""
        value = os.getenv(key)
        if not value:
            raise ValueError(
                f"Missing required environment variable: {key}\n"
                f"Please create a .env file with all required variables. "
                f"See .env.example for reference."
            )
        return value

    def _validate(self):
        """Validate configuration values."""
        # Validate numeric ranges
        if not 0.0 <= self.SCAM_CONFIDENCE_THRESHOLD <= 1.0:
            raise ValueError("SCAM_CONFIDENCE_THRESHOLD must be between 0.0 and 1.0")

        if self.MAX_API_CALLS_PER_MINUTE < 1:
            raise ValueError("MAX_API_CALLS_PER_MINUTE must be at least 1")

        if self.MONITORING_WINDOW_HOURS < 1:
            raise ValueError("MONITORING_WINDOW_HOURS must be at least 1")

        if self.MAX_MESSAGES_TO_CHECK < 1:
            raise ValueError("MAX_MESSAGES_TO_CHECK must be at least 1")

        if self.TIMEOUT_DURATION_MINUTES < 1:
            raise ValueError("TIMEOUT_DURATION_MINUTES must be at least 1")

        # Validate log level
        valid_log_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        if self.LOG_LEVEL not in valid_log_levels:
            raise ValueError(f"LOG_LEVEL must be one of: {', '.join(valid_log_levels)}")

        # Ensure data and logs directories exist
        Path(self.DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
        Path(self.LOG_FILE).parent.mkdir(parents=True, exist_ok=True)

    def __repr__(self):
        """String representation (with sensitive data masked)."""
        return (
            f"Config(\n"
            f"  DISCORD_BOT_TOKEN=***,\n"
            f"  ADMIN_REVIEW_CHANNEL_ID={self.ADMIN_REVIEW_CHANNEL_ID},\n"
            f"  HUGGINGFACE_API_TOKEN=***,\n"
            f"  HUGGINGFACE_MODEL={self.HUGGINGFACE_MODEL},\n"
            f"  SCAM_CONFIDENCE_THRESHOLD={self.SCAM_CONFIDENCE_THRESHOLD},\n"
            f"  DEBUG_MODE={self.DEBUG_MODE}\n"
            f")"
        )


# Create a global config instance
config = Config()
