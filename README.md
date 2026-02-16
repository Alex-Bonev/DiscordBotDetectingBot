# Discord Scam Detection Bot

An automated Discord bot that monitors first messages from new server members and uses AI (via Hugging Face API) to detect potential scam messages. When a scam is detected, the bot automatically mutes the user, deletes the message, and alerts server admins for review.

## Features

- **Automatic Member Tracking**: Monitors when users join your server
- **First Message Analysis**: Analyzes the first message sent by new members using AI
- **Scam Detection**: Uses Hugging Face LLM API to identify scam patterns
- **Automated Moderation**: Automatically timeouts users and deletes scam messages
- **Admin Review System**: Sends detailed reports to an admin channel for final judgment
- **Rate Limiting**: Built-in API rate limiting with exponential backoff
- **Database Tracking**: SQLite database for tracking users and flagged messages
- **Configurable**: Highly configurable thresholds and behavior

## Prerequisites

- **Python 3.10 or higher**
- **Discord Bot Token** (with required permissions)
- **Hugging Face API Token** (free tier available)
- **A Discord server** where you have admin permissions

## Installation

### 1. Clone or Download the Project

```bash
cd DiscordBotDetectingBot
```

### 2. Create a Virtual Environment (Recommended)

```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

## Configuration

### 1. Get Your Discord Bot Token

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Click "New Application" and give it a name
3. Go to the "Bot" tab
4. Click "Add Bot"
5. Under "Token", click "Reset Token" and copy it (save this securely!)
6. Under "Privileged Gateway Intents", enable:
   - **Server Members Intent** (required)
   - **Message Content Intent** (required)

### 2. Invite Bot to Your Server

1. In the Discord Developer Portal, go to "OAuth2" > "URL Generator"
2. Select scopes: **bot**
3. Select bot permissions:
   - **Manage Channels**
   - **Ban Members**
   - **View Channels**
   - **Moderate Members** (to timeout users)
   - **Send Messages**
   - **Manage Messages** (to delete scam messages)
   - **Read Message History**
4. Copy the generated URL and open it in your browser
5. Select your server and authorize the bot

### 3. Get Admin Review Channel ID

1. In Discord, enable Developer Mode: Settings > Advanced > Developer Mode
2. Right-click on the channel where you want admin notifications
3. Click "Copy Channel ID"
4. Save this ID for the configuration

### 4. Get Hugging Face API Token

1. Go to [Hugging Face](https://huggingface.co/) and create a free account
2. Go to [Settings > Access Tokens](https://huggingface.co/settings/tokens)
3. Click "New token"
4. Give it a name (e.g., "Discord Bot") and select "Read" permission
5. Copy the token (save this securely!)

### 5. Create Configuration File

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```

2. Edit `.env` and fill in your values:
   ```env
   DISCORD_BOT_TOKEN=your_discord_bot_token
   ADMIN_REVIEW_CHANNEL_ID=your_channel_id
   HUGGINGFACE_API_TOKEN=your_huggingface_token
   ```

3. Adjust other settings as needed (see `.env.example` for all options)

## Running the Bot

### Start the Bot

```bash
python main.py
```

You should see output like:
```
2024-01-15 10:30:00 - INFO - Discord Scam Detection Bot Starting...
2024-01-15 10:30:01 - INFO - Database initialized successfully
2024-01-15 10:30:02 - INFO - Bot logged in as YourBot#1234
2024-01-15 10:30:02 - INFO - Bot is ready and monitoring for scam messages!
```

### Production Deployment (Oracle Cloud)

The bot runs 24/7 on an Oracle Cloud Always Free VM using systemd. It will keep running after you close your terminal and auto-restart on crashes or server reboots.

**SSH into the server:**
```bash
ssh -i ~/.ssh/oracle-discord-bot.key ubuntu@YOUR_PUBLIC_IP
```

**Useful commands:**
```bash
# Check if bot is running
sudo systemctl status discord-bot

# Restart the bot
sudo systemctl restart discord-bot

# Stop the bot
sudo systemctl stop discord-bot

# Start the bot
sudo systemctl start discord-bot

# View live logs
sudo journalctl -u discord-bot -f

# View last 100 lines of logs
sudo journalctl -u discord-bot -n 100

# View logs from the last hour
sudo journalctl -u discord-bot --since "1 hour ago"
```

**Systemd service file** (`/etc/systemd/system/discord-bot.service`):
```ini
[Unit]
Description=Discord Bot
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/discord-bot
ExecStart=/home/ubuntu/discord-bot/venv/bin/python3 /home/ubuntu/discord-bot/main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

If you edit the service file, reload it:
```bash
sudo systemctl daemon-reload && sudo systemctl restart discord-bot
```

## How It Works

1. **Member Joins**: When a new member joins your server, the bot records them in the database
2. **Message Monitoring**: The bot monitors their first 5 messages (or up to whatever they send, within 24 hours)
3. **AI Analysis**: Each message is sent to Hugging Face LLM for scam detection analysis
4. **Scam Detection**: The AI analyzes for patterns like:
   - Free Nitro/item offers
   - Phishing links
   - Server invites with promises
   - Urgency tactics
   - Suspicious URLs
5. **Action**: If any message's confidence score exceeds threshold (default 70%):
   - User is timed out for 60 minutes (configurable)
   - Message is deleted
   - Admin notification is sent with full details
6. **Admin Review**: Admins can review the flagged message and take further action if needed

**Note**: The bot continues checking up to 5 messages even if earlier messages were legitimate, providing multiple opportunities to catch scammers who may try to appear normal at first.

## Configuration Options

Edit `.env` to customize bot behavior:

| Setting | Default | Description |
|---------|---------|-------------|
| `SCAM_CONFIDENCE_THRESHOLD` | 0.70 | Minimum confidence (0.0-1.0) to flag as scam |
| `MONITORING_WINDOW_HOURS` | 24 | How long after joining to monitor messages |
| `MAX_MESSAGES_TO_CHECK` | 5 | Number of messages to check from new members |
| `TIMEOUT_DURATION_MINUTES` | 60 | How long to mute flagged users |
| `AUTO_DELETE_MESSAGES` | true | Automatically delete scam messages |
| `NOTIFY_ADMINS` | true | Send notifications to admin channel |
| `MAX_API_CALLS_PER_MINUTE` | 15 | Rate limit for Hugging Face API |

## Testing

### Test with Example Messages

Once the bot is running, you can test by:

1. Create a test account and join your server
2. Send test messages:

**Should be flagged:**
- "🎉 FREE NITRO! DM me for codes!"
- "Join discord.gg/scam for free robux!"
- "Click here to verify: bit.ly/scam"

**Should NOT be flagged:**
- "Hi everyone!"
- "Hello! Happy to be here"
- "What's this server about?"

### Check Logs

```bash
# View live logs on server
sudo journalctl -u discord-bot -f

# View last 50 log lines
sudo journalctl -u discord-bot -n 50

# View application log file
cat ~/discord-bot/logs/bot.log
```

## Troubleshooting

### Bot won't start

- **Error: "Missing required environment variable"**
  - Make sure you created `.env` file from `.env.example`
  - Check that all required variables are filled in

- **Error: "Failed to login: Invalid Discord bot token"**
  - Verify your Discord bot token is correct
  - Make sure there are no extra spaces in the token

### Bot can't timeout users

- **Error: "Missing permissions to timeout"**
  - Ensure bot has "Moderate Members" permission
  - Check that bot's role is higher than the member's role
  - Verify bot has permissions in the specific channel

### Bot can't delete messages

- **Error: "Missing permissions to delete message"**
  - Ensure bot has "Manage Messages" permission
  - Check channel-specific permission overrides

### API connection issues

- **Error: "API call failed"**
  - Verify your Hugging Face API token is correct
  - Check your internet connection
  - The free tier has rate limits (15 calls/min default)
  - Model might be loading (can take ~20 seconds on first call)

### False positives

If the bot is flagging too many legitimate messages:
- Increase `SCAM_CONFIDENCE_THRESHOLD` to 0.80 or 0.85
- Restart the bot after changing config

### False negatives

If the bot is missing obvious scams:
- Decrease `SCAM_CONFIDENCE_THRESHOLD` to 0.60 or 0.65
- Check that the Hugging Face API is responding correctly

## Database

The bot uses SQLite to store:
- New member join times
- Flagged messages and detection results
- API usage statistics

Database file: `data/bot_database.db`

To view database contents:
```bash
sqlite3 data/bot_database.db
sqlite> SELECT * FROM flagged_messages;
```

## Security Considerations

- **Never commit your `.env` file** to version control
- **Keep your tokens secure** - treat them like passwords
- **Regularly review** flagged messages to improve accuracy
- **Monitor bot logs** for any suspicious activity
- **Update dependencies** regularly for security patches

## Limitations

- **Hugging Face Free Tier**: Limited to ~15 API calls per minute
- **Context Limitation**: Only checks first message from new members
- **AI Accuracy**: May have false positives/negatives (admin review required)
- **Language Support**: Works best with English messages

## Future Enhancements

Potential features for future development:
- Admin commands for manual review
- Whitelist for trusted users
- Pattern matching for known scam templates
- Multi-language support
- Image/attachment scanning
- Statistics dashboard
- Appeal system for false positives

## Maintenance & Monitoring

### Updating the Bot
After making code changes locally, upload and restart:
```bash
# From your Mac
cd "/Users/alexanderbonev/Desktop/Code Projects/DiscordBotDetectingBot"
scp -i ~/.ssh/oracle-discord-bot.key -r . ubuntu@YOUR_PUBLIC_IP:~/discord-bot/

# Then SSH in and restart
ssh -i ~/.ssh/oracle-discord-bot.key ubuntu@YOUR_PUBLIC_IP
cd ~/discord-bot && rm -rf venv && python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt
sudo systemctl restart discord-bot
```

### Resetting the Database
If you need to clear all tracked data and start fresh:
```bash
ssh -i ~/.ssh/oracle-discord-bot.key ubuntu@YOUR_PUBLIC_IP
rm -rf ~/discord-bot/data
sudo systemctl restart discord-bot
```

### Server Health Checks
```bash
# Check memory usage
free -h

# Check disk usage
df -h

# Check all running services
systemctl list-units --type=service --state=running
```

### Keeping the Server Updated
Run periodically to keep the OS patched:
```bash
sudo apt update && sudo apt upgrade -y
# Reboot if a kernel update was installed
sudo reboot
```

## Support

For issues or questions:
1. Check the logs: `sudo journalctl -u discord-bot -n 100`
2. Review troubleshooting section above
3. Verify all configuration settings
4. Check Discord and Hugging Face API status

## License

This project is provided as-is for educational and security purposes.

## Disclaimer

This bot is an automated tool to assist with moderation but should not be the sole method of server security. Always review flagged messages and maintain active human moderation.
