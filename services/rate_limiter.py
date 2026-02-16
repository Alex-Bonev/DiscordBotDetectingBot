"""
Rate limiter for Hugging Face API calls.
Prevents exceeding API rate limits and implements exponential backoff.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Optional
from collections import deque

from database.queries import get_recent_api_calls
from utils.logger import get_logger

logger = get_logger(__name__)


class RateLimiter:
    """
    Rate limiter for API calls with in-memory tracking and database backup.
    """

    def __init__(self, max_calls_per_minute: int = 15):
        """
        Initialize the rate limiter.

        Args:
            max_calls_per_minute: Maximum number of API calls allowed per minute
        """
        self.max_calls_per_minute = max_calls_per_minute
        self.call_timestamps = deque(maxlen=max_calls_per_minute * 2)
        self.failed_attempts = 0
        self.last_failure_time: Optional[datetime] = None

    async def acquire(self) -> bool:
        """
        Attempt to acquire permission to make an API call.
        Blocks until permission is granted or timeout occurs.

        Returns:
            True if permission granted, False if should skip this call
        """
        # Check if we should apply exponential backoff due to recent failures
        if self.failed_attempts > 0 and self.last_failure_time:
            backoff_seconds = min(2 ** self.failed_attempts, 300)  # Max 5 minutes
            time_since_failure = (datetime.now() - self.last_failure_time).total_seconds()

            if time_since_failure < backoff_seconds:
                wait_time = backoff_seconds - time_since_failure
                logger.warning(
                    f"Exponential backoff active: waiting {wait_time:.1f}s "
                    f"(failures: {self.failed_attempts})"
                )
                await asyncio.sleep(wait_time)

        # Clean up old timestamps (older than 1 minute)
        now = datetime.now()
        cutoff_time = now - timedelta(minutes=1)

        while self.call_timestamps and self.call_timestamps[0] < cutoff_time:
            self.call_timestamps.popleft()

        # Check current rate
        current_calls = len(self.call_timestamps)

        # Also check database for accuracy
        try:
            db_calls = await get_recent_api_calls(minutes=1)
            current_calls = max(current_calls, db_calls)
        except Exception as e:
            logger.warning(f"Failed to check database rate limit: {e}")

        # If at limit, wait until we can make another call
        if current_calls >= self.max_calls_per_minute:
            # Calculate how long to wait
            oldest_call = self.call_timestamps[0]
            wait_time = 60 - (now - oldest_call).total_seconds()

            if wait_time > 0:
                logger.info(
                    f"Rate limit reached ({current_calls}/{self.max_calls_per_minute}). "
                    f"Waiting {wait_time:.1f}s"
                )
                await asyncio.sleep(wait_time)

                # Recursively try again
                return await self.acquire()

        # Add current timestamp
        self.call_timestamps.append(now)
        return True

    def report_success(self):
        """Report a successful API call to reset backoff."""
        if self.failed_attempts > 0:
            logger.info(f"API call succeeded, resetting backoff (was at {self.failed_attempts} failures)")

        self.failed_attempts = 0
        self.last_failure_time = None

    def report_failure(self):
        """Report a failed API call to increase backoff."""
        self.failed_attempts += 1
        self.last_failure_time = datetime.now()

        backoff_seconds = min(2 ** self.failed_attempts, 300)
        logger.warning(
            f"API call failed (failure #{self.failed_attempts}). "
            f"Next backoff: {backoff_seconds}s"
        )

    def get_status(self) -> dict:
        """
        Get current rate limiter status.

        Returns:
            Dictionary with status information
        """
        now = datetime.now()
        cutoff_time = now - timedelta(minutes=1)

        # Count recent calls
        recent_calls = sum(1 for ts in self.call_timestamps if ts >= cutoff_time)

        status = {
            'recent_calls': recent_calls,
            'max_calls_per_minute': self.max_calls_per_minute,
            'available_calls': max(0, self.max_calls_per_minute - recent_calls),
            'failed_attempts': self.failed_attempts,
            'backoff_active': self.failed_attempts > 0
        }

        if self.failed_attempts > 0 and self.last_failure_time:
            backoff_seconds = min(2 ** self.failed_attempts, 300)
            time_since_failure = (now - self.last_failure_time).total_seconds()
            status['backoff_remaining_seconds'] = max(0, backoff_seconds - time_since_failure)

        return status

    def reset(self):
        """Reset the rate limiter state."""
        self.call_timestamps.clear()
        self.failed_attempts = 0
        self.last_failure_time = None
        logger.info("Rate limiter reset")


# Global rate limiter instance
_rate_limiter: Optional[RateLimiter] = None


def get_rate_limiter(max_calls_per_minute: int = None) -> RateLimiter:
    """
    Get the global rate limiter instance.

    Args:
        max_calls_per_minute: Maximum calls per minute (only used on first call)

    Returns:
        RateLimiter instance
    """
    global _rate_limiter

    if _rate_limiter is None:
        if max_calls_per_minute is None:
            from config.settings import config
            max_calls_per_minute = config.MAX_API_CALLS_PER_MINUTE

        _rate_limiter = RateLimiter(max_calls_per_minute)
        logger.info(f"Rate limiter initialized: {max_calls_per_minute} calls/minute")

    return _rate_limiter
