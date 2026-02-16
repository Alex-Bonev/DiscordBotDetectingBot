"""
Database queries and CRUD operations.
All functions use parameterized queries to prevent SQL injection.
"""

from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import json

from database.db_manager import get_database
from utils.logger import get_logger

logger = get_logger(__name__)


# ============================================================================
# NEW MEMBERS QUERIES
# ============================================================================

async def add_new_member(
    user_id: str,
    username: str,
    guild_id: str,
    joined_at: datetime,
    discriminator: str = None
) -> bool:
    """
    Add a new member to track their first message.

    Args:
        user_id: Discord user ID
        username: Discord username
        guild_id: Discord server/guild ID
        joined_at: Timestamp when user joined
        discriminator: User discriminator (optional, deprecated in Discord)

    Returns:
        True if added successfully, False if already exists
    """
    db = get_database()

    try:
        await db.execute(
            """
            INSERT OR IGNORE INTO new_members
            (user_id, username, discriminator, guild_id, joined_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, username, discriminator, guild_id, joined_at.isoformat())
        )
        await db.commit()
        logger.debug(f"Added new member: {username} (ID: {user_id})")
        return True

    except Exception as e:
        logger.error(f"Failed to add new member {username}: {e}")
        await db.rollback()
        return False


async def is_new_member(user_id: str, guild_id: str, window_hours: int = 24, max_messages: int = 5) -> bool:
    """
    Check if a user is a new member who hasn't reached the message check limit.

    Args:
        user_id: Discord user ID
        guild_id: Discord server/guild ID
        window_hours: How many hours after joining to consider "new"
        max_messages: Maximum number of messages to check

    Returns:
        True if user is a new member and hasn't reached the message check limit
    """
    db = get_database()

    try:
        cursor = await db.execute(
            """
            SELECT id FROM new_members
            WHERE user_id = ?
            AND guild_id = ?
            AND messages_checked < ?
            AND datetime(joined_at) >= datetime('now', ? || ' hours')
            """,
            (user_id, guild_id, max_messages, f"-{window_hours}")
        )
        result = await cursor.fetchone()
        return result is not None

    except Exception as e:
        logger.error(f"Failed to check new member status for {user_id}: {e}")
        return False


async def increment_messages_checked(user_id: str, guild_id: str) -> bool:
    """
    Increment the count of messages checked for a new member.

    Args:
        user_id: Discord user ID
        guild_id: Discord server/guild ID

    Returns:
        True if updated successfully
    """
    db = get_database()

    try:
        await db.execute(
            """
            UPDATE new_members
            SET messages_checked = messages_checked + 1
            WHERE user_id = ?
            AND guild_id = ?
            """,
            (user_id, guild_id)
        )
        await db.commit()
        logger.debug(f"Incremented message check count for user {user_id}")
        return True

    except Exception as e:
        logger.error(f"Failed to increment message count for {user_id}: {e}")
        await db.rollback()
        return False


async def get_new_member_info(user_id: str, guild_id: str) -> Optional[Dict[str, Any]]:
    """
    Get information about a new member.

    Args:
        user_id: Discord user ID
        guild_id: Discord server/guild ID

    Returns:
        Dictionary with member info or None if not found
    """
    db = get_database()

    try:
        cursor = await db.execute(
            """
            SELECT user_id, username, discriminator, joined_at, messages_checked
            FROM new_members
            WHERE user_id = ? AND guild_id = ?
            """,
            (user_id, guild_id)
        )
        row = await cursor.fetchone()

        if row:
            return {
                'user_id': row[0],
                'username': row[1],
                'discriminator': row[2],
                'joined_at': row[3],
                'messages_checked': row[4]
            }
        return None

    except Exception as e:
        logger.error(f"Failed to get new member info for {user_id}: {e}")
        return None


# ============================================================================
# FLAGGED MESSAGES QUERIES
# ============================================================================

async def add_flagged_message(
    message_id: str,
    user_id: str,
    username: str,
    guild_id: str,
    channel_id: str,
    message_content: str,
    scam_confidence: float,
    scam_reason: str,
    red_flags: List[str],
    action_taken: str
) -> bool:
    """
    Add a flagged message to the database for admin review.

    Args:
        message_id: Discord message ID
        user_id: Discord user ID
        username: Discord username
        guild_id: Discord server/guild ID
        channel_id: Discord channel ID
        message_content: Full message text
        scam_confidence: Confidence score (0.0-1.0)
        scam_reason: Explanation of why it was flagged
        red_flags: List of specific concerns
        action_taken: Actions performed (e.g., "muted, deleted")

    Returns:
        True if added successfully
    """
    db = get_database()

    try:
        # Convert red_flags list to JSON string
        red_flags_json = json.dumps(red_flags)

        await db.execute(
            """
            INSERT INTO flagged_messages
            (message_id, user_id, username, guild_id, channel_id,
             message_content, scam_confidence, scam_reason, red_flags, action_taken)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (message_id, user_id, username, guild_id, channel_id,
             message_content, scam_confidence, scam_reason, red_flags_json, action_taken)
        )
        await db.commit()
        logger.info(f"Flagged message {message_id} from user {username} (confidence: {scam_confidence})")
        return True

    except Exception as e:
        logger.error(f"Failed to add flagged message {message_id}: {e}")
        await db.rollback()
        return False


async def get_flagged_messages(
    limit: int = 50,
    status: str = "pending"
) -> List[Dict[str, Any]]:
    """
    Get flagged messages for admin review.

    Args:
        limit: Maximum number of messages to retrieve
        status: Filter by review status ('pending', 'confirmed', 'false_positive')

    Returns:
        List of flagged message dictionaries
    """
    db = get_database()

    try:
        if status:
            cursor = await db.execute(
                """
                SELECT message_id, user_id, username, guild_id, channel_id,
                       message_content, scam_confidence, scam_reason, red_flags,
                       action_taken, admin_review_status, created_at
                FROM flagged_messages
                WHERE admin_review_status = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (status, limit)
            )
        else:
            cursor = await db.execute(
                """
                SELECT message_id, user_id, username, guild_id, channel_id,
                       message_content, scam_confidence, scam_reason, red_flags,
                       action_taken, admin_review_status, created_at
                FROM flagged_messages
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,)
            )

        rows = await cursor.fetchall()
        messages = []

        for row in rows:
            messages.append({
                'message_id': row[0],
                'user_id': row[1],
                'username': row[2],
                'guild_id': row[3],
                'channel_id': row[4],
                'message_content': row[5],
                'scam_confidence': row[6],
                'scam_reason': row[7],
                'red_flags': json.loads(row[8]) if row[8] else [],
                'action_taken': row[9],
                'admin_review_status': row[10],
                'created_at': row[11]
            })

        return messages

    except Exception as e:
        logger.error(f"Failed to get flagged messages: {e}")
        return []


async def update_review_status(
    message_id: str,
    status: str,
    reviewed_by: str
) -> bool:
    """
    Update the admin review status of a flagged message.

    Args:
        message_id: Discord message ID
        status: New status ('confirmed', 'false_positive')
        reviewed_by: Admin user ID

    Returns:
        True if updated successfully
    """
    db = get_database()

    try:
        await db.execute(
            """
            UPDATE flagged_messages
            SET admin_review_status = ?,
                admin_reviewed_by = ?,
                admin_reviewed_at = CURRENT_TIMESTAMP
            WHERE message_id = ?
            """,
            (status, reviewed_by, message_id)
        )
        await db.commit()
        logger.info(f"Updated review status for message {message_id} to {status}")
        return True

    except Exception as e:
        logger.error(f"Failed to update review status for {message_id}: {e}")
        await db.rollback()
        return False


# ============================================================================
# API USAGE QUERIES
# ============================================================================

async def log_api_call(
    success: bool,
    response_time_ms: int = None,
    error_message: str = None
) -> bool:
    """
    Log an API call for rate limiting and monitoring.

    Args:
        success: Whether the API call succeeded
        response_time_ms: Response time in milliseconds
        error_message: Error message if failed

    Returns:
        True if logged successfully
    """
    db = get_database()

    try:
        await db.execute(
            """
            INSERT INTO api_usage
            (request_timestamp, response_time_ms, success, error_message)
            VALUES (CURRENT_TIMESTAMP, ?, ?, ?)
            """,
            (response_time_ms, success, error_message)
        )
        await db.commit()
        return True

    except Exception as e:
        logger.error(f"Failed to log API call: {e}")
        return False


async def get_recent_api_calls(minutes: int = 1) -> int:
    """
    Get the count of API calls in the last N minutes.

    Args:
        minutes: Time window in minutes

    Returns:
        Number of API calls in the time window
    """
    db = get_database()

    try:
        cursor = await db.execute(
            """
            SELECT COUNT(*) FROM api_usage
            WHERE datetime(request_timestamp) >= datetime('now', ? || ' minutes')
            """,
            (f"-{minutes}",)
        )
        result = await cursor.fetchone()
        return result[0] if result else 0

    except Exception as e:
        logger.error(f"Failed to get recent API calls: {e}")
        return 0


# ============================================================================
# BOT CONFIG QUERIES
# ============================================================================

async def get_config_value(key: str) -> Optional[str]:
    """
    Get a configuration value from the database.

    Args:
        key: Configuration key

    Returns:
        Configuration value or None if not found
    """
    db = get_database()

    try:
        cursor = await db.execute(
            "SELECT value FROM bot_config WHERE key = ?",
            (key,)
        )
        result = await cursor.fetchone()
        return result[0] if result else None

    except Exception as e:
        logger.error(f"Failed to get config value for {key}: {e}")
        return None


async def set_config_value(key: str, value: str) -> bool:
    """
    Set a configuration value in the database.

    Args:
        key: Configuration key
        value: Configuration value

    Returns:
        True if set successfully
    """
    db = get_database()

    try:
        await db.execute(
            """
            INSERT OR REPLACE INTO bot_config (key, value, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            """,
            (key, value)
        )
        await db.commit()
        logger.debug(f"Set config value: {key} = {value}")
        return True

    except Exception as e:
        logger.error(f"Failed to set config value for {key}: {e}")
        await db.rollback()
        return False
