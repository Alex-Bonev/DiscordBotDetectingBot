"""
Database connection and initialization manager.
Handles async SQLite operations and table creation.
"""

import aiosqlite
from pathlib import Path
from typing import Optional
from contextlib import asynccontextmanager

from database.models import ALL_TABLES, DEFAULT_CONFIG_VALUES
from utils.logger import get_logger

logger = get_logger(__name__)

# Global database connection
_db_connection: Optional[aiosqlite.Connection] = None


async def initialize_database(db_path: str = None) -> aiosqlite.Connection:
    """
    Initialize the database connection and create tables if they don't exist.

    Args:
        db_path: Path to the SQLite database file. If None, uses config.

    Returns:
        Database connection object
    """
    global _db_connection

    # Use config if path not provided
    if db_path is None:
        from config.settings import config
        db_path = config.DATABASE_PATH

    # Ensure database directory exists
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)

    # Create connection
    logger.info(f"Initializing database at: {db_path}")
    _db_connection = await aiosqlite.connect(db_path)

    # Enable foreign keys
    await _db_connection.execute("PRAGMA foreign_keys = ON;")

    # Create all tables and indexes
    for sql_statement in ALL_TABLES:
        try:
            await _db_connection.execute(sql_statement)
            logger.debug(f"Executed: {sql_statement[:50]}...")
        except Exception as e:
            logger.error(f"Failed to execute SQL: {sql_statement[:100]}")
            logger.error(f"Error: {e}")
            raise

    await _db_connection.commit()
    logger.info("Database tables created successfully")

    # Insert default config values if they don't exist
    await _insert_default_config()

    return _db_connection


async def _insert_default_config():
    """Insert default configuration values into bot_config table."""
    global _db_connection

    for key, value, description in DEFAULT_CONFIG_VALUES:
        try:
            await _db_connection.execute(
                """
                INSERT OR IGNORE INTO bot_config (key, value, description)
                VALUES (?, ?, ?)
                """,
                (key, value, description)
            )
        except Exception as e:
            logger.warning(f"Failed to insert default config {key}: {e}")

    await _db_connection.commit()
    logger.debug("Default configuration values inserted")


def get_database() -> aiosqlite.Connection:
    """
    Get the global database connection.

    Returns:
        Database connection object

    Raises:
        RuntimeError: If database hasn't been initialized
    """
    if _db_connection is None:
        raise RuntimeError(
            "Database not initialized. Call initialize_database() first."
        )
    return _db_connection


@asynccontextmanager
async def get_db_transaction():
    """
    Context manager for database transactions with automatic commit/rollback.

    Usage:
        async with get_db_transaction() as db:
            await db.execute("INSERT INTO ...")
            await db.execute("UPDATE ...")
            # Automatically commits on success, rolls back on exception

    Yields:
        Database connection with transaction
    """
    db = get_database()
    try:
        yield db
        await db.commit()
    except Exception as e:
        await db.rollback()
        logger.error(f"Database transaction failed, rolled back: {e}")
        raise


async def close_database():
    """Close the database connection gracefully."""
    global _db_connection

    if _db_connection:
        logger.info("Closing database connection")
        await _db_connection.close()
        _db_connection = None
        logger.info("Database connection closed")


async def cleanup_old_records(days: int = 30):
    """
    Clean up old records from the database to save space.

    Args:
        days: Remove records older than this many days
    """
    db = get_database()

    try:
        # Delete old API usage records
        result = await db.execute(
            """
            DELETE FROM api_usage
            WHERE datetime(created_at) < datetime('now', ? || ' days')
            """,
            (f"-{days}",)
        )
        api_deleted = result.rowcount

        # Delete old new_members records where messages have been checked
        result = await db.execute(
            """
            DELETE FROM new_members
            WHERE messages_checked > 0
            AND datetime(created_at) < datetime('now', ? || ' days')
            """,
            (f"-{days}",)
        )
        members_deleted = result.rowcount

        await db.commit()
        logger.info(
            f"Cleaned up old records: {api_deleted} API usage, "
            f"{members_deleted} new members"
        )

    except Exception as e:
        logger.error(f"Failed to clean up old records: {e}")
        await db.rollback()


async def get_database_stats() -> dict:
    """
    Get statistics about the database contents.

    Returns:
        Dictionary with database statistics
    """
    db = get_database()

    stats = {}

    try:
        # Count new members
        cursor = await db.execute("SELECT COUNT(*) FROM new_members")
        stats['total_new_members'] = (await cursor.fetchone())[0]

        # Count members still being monitored
        cursor = await db.execute(
            "SELECT COUNT(*) FROM new_members WHERE messages_checked < 5"
        )
        stats['members_being_monitored'] = (await cursor.fetchone())[0]

        # Count flagged messages
        cursor = await db.execute("SELECT COUNT(*) FROM flagged_messages")
        stats['total_flagged_messages'] = (await cursor.fetchone())[0]

        # Count pending admin reviews
        cursor = await db.execute(
            "SELECT COUNT(*) FROM flagged_messages WHERE admin_review_status = 'pending'"
        )
        stats['pending_admin_reviews'] = (await cursor.fetchone())[0]

        # Count API calls in last 24 hours
        cursor = await db.execute(
            """
            SELECT COUNT(*) FROM api_usage
            WHERE datetime(request_timestamp) >= datetime('now', '-1 day')
            """
        )
        stats['api_calls_24h'] = (await cursor.fetchone())[0]

        # Calculate average API response time
        cursor = await db.execute(
            """
            SELECT AVG(response_time_ms) FROM api_usage
            WHERE success = TRUE AND response_time_ms IS NOT NULL
            """
        )
        avg_response = (await cursor.fetchone())[0]
        stats['avg_api_response_ms'] = round(avg_response, 2) if avg_response else 0

        return stats

    except Exception as e:
        logger.error(f"Failed to get database stats: {e}")
        return {}
