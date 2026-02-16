"""
Discord event handlers for the scam detection bot.
Handles member joins, messages, and scam detection workflow.
"""

from datetime import datetime, timezone

import discord

from config.settings import config
from database import queries
from services.llm_service import get_llm_service
from bot.moderation import timeout_user, delete_message, notify_admins
from utils.logger import get_logger
from utils.env_updater import update_env_variable

logger = get_logger(__name__)


async def _setup_admin_review_channel(client: discord.Client):
    """
    Setup the admin review channel. Creates it if it doesn't exist.

    Args:
        client: Discord client instance
    """
    # Check if we already have a channel ID configured
    if config.ADMIN_REVIEW_CHANNEL_ID:
        try:
            channel_id = int(config.ADMIN_REVIEW_CHANNEL_ID)
            channel = client.get_channel(channel_id)

            if channel:
                logger.info(f"Admin review channel found: #{channel.name}")
                return
            else:
                logger.warning(
                    f"Admin review channel with ID {channel_id} not found. "
                    f"Will attempt to create a new one."
                )
        except ValueError:
            logger.warning(
                f"Invalid ADMIN_REVIEW_CHANNEL_ID: {config.ADMIN_REVIEW_CHANNEL_ID}. "
                f"Will attempt to create a new channel."
            )

    # No valid channel ID - create the channel in each guild
    for guild in client.guilds:
        try:
            # Check if admin-review channel already exists
            existing_channel = discord.utils.get(guild.text_channels, name="admin-review")

            if existing_channel:
                logger.info(
                    f"Found existing admin-review channel in {guild.name}: #{existing_channel.name}"
                )
                channel_id = existing_channel.id
            else:
                # Create permissions - only administrators can view
                overwrites = {
                    guild.default_role: discord.PermissionOverwrite(read_messages=False),
                    guild.me: discord.PermissionOverwrite(
                        read_messages=True,
                        send_messages=True,
                        embed_links=True
                    )
                }

                # Add administrator role permissions
                admin_roles = [role for role in guild.roles if role.permissions.administrator]
                for admin_role in admin_roles:
                    overwrites[admin_role] = discord.PermissionOverwrite(
                        read_messages=True,
                        send_messages=True,
                        manage_messages=True
                    )

                # Create the channel
                channel = await guild.create_text_channel(
                    name="admin-review",
                    overwrites=overwrites,
                    topic="Admin review channel for flagged scam messages",
                    reason="Created by bot for scam detection review"
                )

                logger.info(f"Created admin-review channel in {guild.name}: #{channel.name}")
                channel_id = channel.id

                # Send welcome message
                await channel.send(
                    "**Admin Review Channel Created**\n\n"
                    "This channel will receive notifications about potentially malicious messages "
                    "detected by the scam detection bot. Only administrators can view this channel. "
                    "If you move this channels location, make sure it remains admin-only.\n\n"
                    f"Channel ID: `{channel_id}`"
                )

            # Update the .env file with the channel ID (use the first guild's channel)
            if not config.ADMIN_REVIEW_CHANNEL_ID:
                success = update_env_variable("ADMIN_REVIEW_CHANNEL_ID", str(channel_id))
                if success:
                    logger.info(f"Updated .env file with ADMIN_REVIEW_CHANNEL_ID={channel_id}")
                    # Update config in memory
                    config.ADMIN_REVIEW_CHANNEL_ID = str(channel_id)
                else:
                    logger.warning("Failed to update .env file with channel ID")

                # Only set up for the first guild
                break

        except discord.Forbidden:
            logger.error(
                f"Missing permissions to create channel in {guild.name}. "
                f"Bot needs 'Manage Channels' permission."
            )
        except Exception as e:
            logger.error(f"Error creating admin review channel in {guild.name}: {e}")


def register_handlers(client: discord.Client):
    """
    Register all event handlers with the Discord client.

    Args:
        client: Discord client instance
    """

    @client.event
    async def on_ready():
        """Called when the bot is ready and connected to Discord."""
        logger.info(f"Bot logged in as {client.user.name} (ID: {client.user.id})")
        logger.info(f"Connected to {len(client.guilds)} guild(s)")

        # Setup admin review channel
        try:
            await _setup_admin_review_channel(client)
        except Exception as e:
            logger.error(f"Error setting up admin review channel: {e}")

        # Log bot permissions
        for guild in client.guilds:
            me = guild.me
            if me:
                perms = me.guild_permissions
                logger.info(f"Guild: {guild.name}")
                logger.info(f"  - Can timeout members: {perms.moderate_members}")
                logger.info(f"  - Can manage messages: {perms.manage_messages}")
                logger.info(f"  - Can view channels: {perms.view_channel}")
                logger.info(f"  - Can send messages: {perms.send_messages}")

                if not perms.moderate_members or not perms.manage_messages:
                    logger.warning(
                        f"Missing required permissions in {guild.name}! "
                        f"Bot needs 'Moderate Members' and 'Manage Messages'."
                    )

        logger.info("Bot is ready and monitoring for scam messages!")

    @client.event
    async def on_member_join(member: discord.Member):
        """
        Called when a new member joins the server.
        Tracks the member in the database to monitor their first message.

        Args:
            member: The member who joined
        """
        logger.info(f"New member joined: {member.name} (ID: {member.id}) in {member.guild.name}")

        try:
            # Get account age
            account_created = member.created_at
            account_age_days = (datetime.now(timezone.utc) - account_created).days

            # Log suspicious new accounts
            if account_age_days < 7:
                logger.warning(
                    f"Very new account joined: {member.name} "
                    f"(created {account_age_days} days ago)"
                )

            # Add to database
            success = await queries.add_new_member(
                user_id=str(member.id),
                username=member.name,
                guild_id=str(member.guild.id),
                joined_at=datetime.now(timezone.utc),
                discriminator=member.discriminator if hasattr(member, 'discriminator') else None
            )

            if success:
                logger.debug(f"Added {member.name} to new members tracking")
            else:
                logger.warning(f"Failed to add {member.name} to database (may already exist)")

        except Exception as e:
            logger.error(f"Error handling member join for {member.name}: {e}")

    @client.event
    async def on_message(message: discord.Message):
        """
        Called when a message is sent in any channel the bot can see.
        Checks if it's a first message from a new member and analyzes for scams.

        Args:
            message: The message that was sent
        """
        # Skip messages from bots
        if message.author.bot:
            return

        # Skip DMs
        if not message.guild:
            return

        # Skip empty messages
        if not message.content or not message.content.strip():
            return

        try:
            user_id = str(message.author.id)
            guild_id = str(message.guild.id)

            # Check if this is a new member we're tracking and haven't reached message limit
            is_new = await queries.is_new_member(
                user_id,
                guild_id,
                window_hours=config.MONITORING_WINDOW_HOURS,
                max_messages=config.MAX_MESSAGES_TO_CHECK
            )

            if not is_new:
                return  # Not a new member or already checked max messages

            # Get current message count
            member_info = await queries.get_new_member_info(user_id, guild_id)
            message_number = member_info.get('messages_checked', 0) + 1 if member_info else 1

            logger.info(
                f"Message #{message_number} from new member {message.author.name}: "
                f"\"{message.content[:50]}...\""
            )

            # Get user information for analysis
            account_created = message.author.created_at
            account_age_days = (datetime.now(timezone.utc) - account_created).days

            user_info = {
                'username': message.author.name,
                'account_age_days': account_age_days,
                'has_avatar': message.author.avatar is not None
            }

            # Analyze message with LLM
            llm_service = get_llm_service()
            result = await llm_service.detect_scam(message.content, user_info)

            if result is None:
                logger.error(
                    f"Failed to analyze message from {message.author.name}, "
                    f"marking as checked anyway"
                )
                await queries.increment_messages_checked(user_id, guild_id)
                return

            # Log result
            is_scam = result['is_scam']
            confidence = result['confidence']
            reason = result['reason']
            red_flags = result.get('red_flags', [])

            logger.info(
                f"Analysis result for {message.author.name}: "
                f"is_scam={is_scam}, confidence={confidence:.2f}"
            )

            # Check if confidence exceeds threshold
            if is_scam and confidence >= config.SCAM_CONFIDENCE_THRESHOLD:
                logger.warning(
                    f"SCAM DETECTED from {message.author.name} "
                    f"(confidence: {confidence:.2f})"
                )
                logger.warning(f"Reason: {reason}")
                # logger.warning(f"Red flags: {', '.join(red_flags)}")

                # Take moderation actions
                actions_taken = []

                # Timeout user
                timeout_success = await timeout_user(
                    message.author,
                    duration_minutes=config.TIMEOUT_DURATION_MINUTES
                )
                if timeout_success:
                    actions_taken.append("timed out")

                # Delete message
                if config.AUTO_DELETE_MESSAGES:
                    delete_success = await delete_message(message)
                    if delete_success:
                        actions_taken.append("deleted")

                # Notify admins
                if config.NOTIFY_ADMINS and config.ADMIN_REVIEW_CHANNEL_ID:
                    try:
                        admin_channel = client.get_channel(int(config.ADMIN_REVIEW_CHANNEL_ID))
                        if admin_channel:
                            notify_success = await notify_admins(
                                admin_channel,
                                message,
                                result,
                                actions_taken,
                                user_info
                            )
                            if notify_success:
                                actions_taken.append("reported to admins")
                        else:
                            logger.warning("Admin review channel not found, cannot send notification")
                    except (ValueError, TypeError):
                        logger.error(f"Invalid admin channel ID: {config.ADMIN_REVIEW_CHANNEL_ID}")

                # Store in database
                await queries.add_flagged_message(
                    message_id=str(message.id),
                    user_id=user_id,
                    username=message.author.name,
                    guild_id=guild_id,
                    channel_id=str(message.channel.id),
                    message_content=message.content,
                    scam_confidence=confidence,
                    scam_reason=reason,
                    red_flags=red_flags,
                    action_taken=", ".join(actions_taken) if actions_taken else "none"
                )

                # logger.info(f"Actions taken: {', '.join(actions_taken)}")

            else:
                logger.info(
                    f"Message #{message_number} from {message.author.name} appears legitimate "
                    f"(confidence: {confidence:.2f})"
                )

            # Increment message check count
            await queries.increment_messages_checked(user_id, guild_id)

            # Log progress
            if message_number >= config.MAX_MESSAGES_TO_CHECK:
                logger.info(
                    f"Completed checking {config.MAX_MESSAGES_TO_CHECK} messages "
                    f"from {message.author.name}"
                )

        except Exception as e:
            logger.error(f"Error processing message from {message.author.name}: {e}", exc_info=True)

    @client.event
    async def on_error(event: str, *args, **kwargs):
        """
        Global error handler for Discord events.

        Args:
            event: The event that raised the error
        """
        logger.error(f"Discord event error in {event}", exc_info=True)

    logger.info("Event handlers registered")
