"""
Message formatting utilities for Discord embeds.
Creates formatted embeds for admin notifications.
"""

from datetime import datetime
from typing import List, Dict, Any
import html

import discord


def create_flagged_message_embed(
    message: discord.Message,
    detection_result: Dict[str, Any],
    actions_taken: List[str],
    user_info: Dict[str, Any]
) -> discord.Embed:
    """
    Create a rich embed for admin review of a flagged message.

    Args:
        message: The original flagged message
        detection_result: Results from scam detection
        actions_taken: List of actions performed
        user_info: Information about the user

    Returns:
        Formatted Discord embed
    """
    # Extract detection info
    confidence = detection_result.get('confidence', 0.0)
    reason = detection_result.get('reason', 'No reason provided')
    red_flags = detection_result.get('red_flags', [])

    # Determine embed color based on confidence
    if confidence >= 0.9:
        color = discord.Color.red()  # High confidence - red
    elif confidence >= 0.75:
        color = discord.Color.orange()  # Medium-high confidence - orange
    else:
        color = discord.Color.yellow()  # Lower confidence - yellow

    # Create embed
    embed = discord.Embed(
        title="🚨 Scam Message Detected",
        description=f"A suspicious first message was detected and automatically flagged.",
        color=color,
        timestamp=datetime.utcnow()
    )

    # User information
    account_age_days = user_info.get('account_age_days', 'Unknown')
    has_avatar = user_info.get('has_avatar', False)

    embed.add_field(
        name="👤 User",
        value=(
            f"**Username:** {sanitize_text(message.author.name)}\n"
            f"**User ID:** `{message.author.id}`\n"
            f"**Mention:** {message.author.mention}\n"
            f"**Account Age:** {account_age_days} days\n"
            f"**Has Avatar:** {'Yes' if has_avatar else 'No'}"
        ),
        inline=False
    )

    # Message information
    # Truncate message if too long
    message_content = message.content
    if len(message_content) > 1000:
        message_content = message_content[:1000] + "... [truncated]"

    embed.add_field(
        name="💬 Message Content",
        value=f"```\n{sanitize_text(message_content)}\n```",
        inline=False
    )

    # Detection details
    confidence_percent = int(confidence * 100)
    embed.add_field(
        name="🔍 Detection Details",
        value=(
            f"**Confidence:** {confidence_percent}%\n"
            f"**Reason:** {sanitize_text(reason)}"
        ),
        inline=False
    )

    # Red flags
    if red_flags:
        red_flags_text = "\n".join([f"• {sanitize_text(flag)}" for flag in red_flags[:10]])
        embed.add_field(
            name="🚩 Red Flags",
            value=red_flags_text,
            inline=False
        )

    # Actions taken
    if actions_taken:
        actions_text = "\n".join([f"✓ {action.capitalize()}" for action in actions_taken])
        embed.add_field(
            name="⚡ Actions Taken",
            value=actions_text,
            inline=False
        )

    # Context information
    embed.add_field(
        name="📍 Context",
        value=(
            f"**Channel:** {message.channel.mention}\n"
            f"**Server:** {sanitize_text(message.guild.name)}\n"
            f"**Message ID:** `{message.id}`"
        ),
        inline=False
    )

    # Footer with instructions
    embed.set_footer(
        text="Use the buttons below to ban the user or unmute them if this is a false positive."
    )

    # Add user avatar as thumbnail if available
    if message.author.avatar:
        embed.set_thumbnail(url=message.author.avatar.url)

    return embed


def sanitize_text(text: str) -> str:
    """
    Sanitize text to prevent injection and formatting issues.

    Args:
        text: Text to sanitize

    Returns:
        Sanitized text
    """
    if not text:
        return ""

    # Escape HTML entities
    text = html.escape(text)

    # Remove or escape Discord markdown that could break formatting
    # Keep text readable but safe
    text = text.replace('`', '\\`')
    text = text.replace('*', '\\*')
    text = text.replace('_', '\\_')
    text = text.replace('~', '\\~')
    text = text.replace('|', '\\|')

    # Limit length to prevent abuse
    max_length = 1024
    if len(text) > max_length:
        text = text[:max_length] + "..."

    return text


def create_stats_embed(stats: Dict[str, Any]) -> discord.Embed:
    """
    Create an embed showing bot statistics.

    Args:
        stats: Dictionary with bot statistics

    Returns:
        Formatted Discord embed
    """
    embed = discord.Embed(
        title="📊 Bot Statistics",
        description="Current bot performance and activity statistics",
        color=discord.Color.blue(),
        timestamp=datetime.utcnow()
    )

    # Member tracking
    embed.add_field(
        name="👥 Member Tracking",
        value=(
            f"**Total New Members:** {stats.get('total_new_members', 0)}\n"
            f"**Pending Checks:** {stats.get('pending_first_messages', 0)}"
        ),
        inline=True
    )

    # Scam detection
    embed.add_field(
        name="🚨 Scam Detection",
        value=(
            f"**Total Flagged:** {stats.get('total_flagged_messages', 0)}\n"
            f"**Pending Review:** {stats.get('pending_admin_reviews', 0)}"
        ),
        inline=True
    )

    # API usage
    embed.add_field(
        name="🔌 API Usage (24h)",
        value=(
            f"**API Calls:** {stats.get('api_calls_24h', 0)}\n"
            f"**Avg Response:** {stats.get('avg_api_response_ms', 0)}ms"
        ),
        inline=True
    )

    embed.set_footer(text="Statistics from database")

    return embed


def create_error_embed(error_message: str) -> discord.Embed:
    """
    Create an embed for error notifications.

    Args:
        error_message: The error message to display

    Returns:
        Formatted Discord embed
    """
    embed = discord.Embed(
        title="❌ Error",
        description=sanitize_text(error_message),
        color=discord.Color.red(),
        timestamp=datetime.utcnow()
    )

    return embed
