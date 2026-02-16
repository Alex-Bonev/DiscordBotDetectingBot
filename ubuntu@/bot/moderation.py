"""
Moderation actions for handling scam messages.
Includes timeout, message deletion, and admin notifications.
"""

from datetime import timedelta
from typing import List, Dict, Any

import discord
from discord.ui import View, Button

from utils.message_formatter import create_flagged_message_embed
from utils.logger import get_logger

logger = get_logger(__name__)


async def timeout_user(member: discord.Member, duration_minutes: int) -> bool:
    """
    Timeout (mute) a user for a specified duration.

    Args:
        member: The member to timeout
        duration_minutes: Duration of timeout in minutes

    Returns:
        True if timeout was successful
    """
    try:
        duration = timedelta(minutes=duration_minutes)

        await member.timeout(
            duration,
            reason=f"Scam message detected by automated system"
        )

        logger.info(
            f"Timed out user {member.name} (ID: {member.id}) "
            f"for {duration_minutes} minutes"
        )
        return True

    except discord.Forbidden:
        logger.error(
            f"Missing permissions to timeout {member.name}. "
            f"Bot needs 'Moderate Members' permission."
        )
        return False

    except discord.HTTPException as e:
        logger.error(f"Failed to timeout {member.name}: {e}")
        return False

    except Exception as e:
        logger.error(f"Unexpected error timing out {member.name}: {e}")
        return False


async def delete_message(message: discord.Message) -> bool:
    """
    Delete a message.

    Args:
        message: The message to delete

    Returns:
        True if deletion was successful
    """
    try:
        await message.delete()

        logger.info(
            f"Deleted message {message.id} from {message.author.name} "
            f"in #{message.channel.name}"
        )
        return True

    except discord.Forbidden:
        logger.error(
            f"Missing permissions to delete message in #{message.channel.name}. "
            f"Bot needs 'Manage Messages' permission."
        )
        return False

    except discord.NotFound:
        logger.warning(f"Message {message.id} already deleted")
        return False

    except discord.HTTPException as e:
        logger.error(f"Failed to delete message {message.id}: {e}")
        return False

    except Exception as e:
        logger.error(f"Unexpected error deleting message {message.id}: {e}")
        return False


async def notify_admins(
    admin_channel: discord.TextChannel,
    message: discord.Message,
    detection_result: Dict[str, Any],
    actions_taken: List[str],
    user_info: Dict[str, Any]
) -> bool:
    """
    Send a notification to the admin review channel about a flagged message.
    Includes interactive buttons for banning or unmuting the user.

    Args:
        admin_channel: The channel to send the notification to
        message: The original flagged message
        detection_result: Results from scam detection (confidence, reason, etc.)
        actions_taken: List of actions taken (e.g., ["timed out", "deleted"])
        user_info: Information about the user

    Returns:
        True if notification was sent successfully
    """
    try:
        # Create embed
        embed = create_flagged_message_embed(
            message=message,
            detection_result=detection_result,
            actions_taken=actions_taken,
            user_info=user_info
        )

        # Create moderation action buttons
        view = ModerationActionsView(
            member=message.author,
            user_id=message.author.id,
            username=message.author.name
        )

        # Send to admin channel with buttons
        await admin_channel.send(embed=embed, view=view)

        logger.info(
            f"Sent admin notification with action buttons for message from {message.author.name} "
            f"to #{admin_channel.name}"
        )
        return True

    except discord.Forbidden:
        logger.error(
            f"Missing permissions to send to #{admin_channel.name}. "
            f"Bot needs 'Send Messages' permission."
        )
        return False

    except discord.HTTPException as e:
        logger.error(f"Failed to send admin notification: {e}")
        return False

    except Exception as e:
        logger.error(f"Unexpected error sending admin notification: {e}")
        return False


async def unmute_user(member: discord.Member) -> bool:
    """
    Remove timeout from a user (for admin commands or appeals).

    Args:
        member: The member to unmute

    Returns:
        True if successful
    """
    try:
        await member.timeout(None, reason="Timeout removed by admin")

        logger.info(f"Removed timeout from user {member.name} (ID: {member.id})")
        return True

    except discord.Forbidden:
        logger.error(f"Missing permissions to remove timeout from {member.name}")
        return False

    except discord.HTTPException as e:
        logger.error(f"Failed to remove timeout from {member.name}: {e}")
        return False

    except Exception as e:
        logger.error(f"Unexpected error removing timeout from {member.name}: {e}")
        return False


async def ban_user(member: discord.Member, reason: str = "Confirmed scammer") -> bool:
    """
    Ban a user from the server.

    Args:
        member: The member to ban
        reason: Reason for the ban

    Returns:
        True if successful
    """
    try:
        await member.ban(reason=reason, delete_message_seconds=86400)  # Delete messages from last 24h

        logger.info(f"Banned user {member.name} (ID: {member.id}) - Reason: {reason}")
        return True

    except discord.Forbidden:
        logger.error(
            f"Missing permissions to ban {member.name}. "
            f"Bot needs 'Ban Members' permission."
        )
        return False

    except discord.HTTPException as e:
        logger.error(f"Failed to ban {member.name}: {e}")
        return False

    except Exception as e:
        logger.error(f"Unexpected error banning {member.name}: {e}")
        return False


class ModerationActionsView(View):
    """
    Interactive buttons for admin moderation actions.
    Allows admins to ban or unmute flagged users with a single click.
    """

    def __init__(self, member: discord.Member, user_id: int, username: str):
        """
        Initialize the moderation view.

        Args:
            member: The Discord member object (may be None if user left)
            user_id: The user's Discord ID
            username: The user's username
        """
        super().__init__(timeout=None)  # Buttons don't expire
        self.member = member
        self.user_id = user_id
        self.username = username

    @discord.ui.button(label="Ban User", style=discord.ButtonStyle.danger, emoji="🔨")
    async def ban_button(self, interaction: discord.Interaction, button: Button):
        """Handle ban button click."""
        # Defer the response to prevent timeout
        await interaction.response.defer()

        # Check if the user is still in the server
        if not self.member:
            # Try to fetch the member again
            try:
                self.member = await interaction.guild.fetch_member(self.user_id)
            except (discord.NotFound, discord.HTTPException):
                await interaction.followup.send(
                    embed=discord.Embed(
                        title="❌ Cannot Ban User",
                        description=f"User **{self.username}** (ID: `{self.user_id}`) has already left the server.",
                        color=discord.Color.red()
                    )
                )
                # Disable buttons
                self.ban_button.disabled = True
                self.unmute_button.disabled = True
                await interaction.message.edit(view=self)
                return

        # Perform the ban
        success = await ban_user(self.member, reason=f"Scammer - Banned by {interaction.user.name}")

        if success:
            # Send confirmation message
            embed = discord.Embed(
                title="✅ User Banned",
                description=(
                    f"**{self.username}** (ID: `{self.user_id}`) has been permanently banned.\n\n"
                    f"**Action taken by:** {interaction.user.mention}\n"
                    f"**Messages deleted:** Last 24 hours"
                ),
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)

            # Disable both buttons after action is taken
            self.ban_button.disabled = True
            self.unmute_button.disabled = True
            await interaction.message.edit(view=self)

        else:
            # Send error message
            embed = discord.Embed(
                title="❌ Ban Failed",
                description=(
                    f"Failed to ban **{self.username}**. "
                    f"Check bot permissions and logs for details."
                ),
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)

    @discord.ui.button(label="Unmute User", style=discord.ButtonStyle.success, emoji="✅")
    async def unmute_button(self, interaction: discord.Interaction, button: Button):
        """Handle unmute button click."""
        # Defer the response to prevent timeout
        await interaction.response.defer()

        # Check if the user is still in the server
        if not self.member:
            # Try to fetch the member again
            try:
                self.member = await interaction.guild.fetch_member(self.user_id)
            except (discord.NotFound, discord.HTTPException):
                await interaction.followup.send(
                    embed=discord.Embed(
                        title="❌ Cannot Unmute User",
                        description=f"User **{self.username}** (ID: `{self.user_id}`) has already left the server.",
                        color=discord.Color.red()
                    )
                )
                # Disable buttons
                self.ban_button.disabled = True
                self.unmute_button.disabled = True
                await interaction.message.edit(view=self)
                return

        # Perform the unmute
        success = await unmute_user(self.member)

        if success:
            # Send confirmation message
            embed = discord.Embed(
                title="✅ User Unmuted",
                description=(
                    f"**{self.username}** (ID: `{self.user_id}`) has been unmuted.\n\n"
                    f"**Action taken by:** {interaction.user.mention}\n"
                    f"**Note:** User can now send messages again. This was likely a false positive."
                ),
                color=discord.Color.green()
            )
            await interaction.followup.send(embed=embed)

            # Disable both buttons after action is taken
            self.ban_button.disabled = True
            self.unmute_button.disabled = True
            await interaction.message.edit(view=self)

        else:
            # Send error message
            embed = discord.Embed(
                title="❌ Unmute Failed",
                description=(
                    f"Failed to unmute **{self.username}**. "
                    f"Check bot permissions and logs for details."
                ),
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed)
