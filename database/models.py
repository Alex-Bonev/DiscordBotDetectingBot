"""
Database schema definitions for the Discord Scam Detection Bot.
Contains SQL statements for table creation and indexes.
"""

# Table: new_members
# Tracks users who recently joined the server to monitor their first messages
CREATE_NEW_MEMBERS_TABLE = """
CREATE TABLE IF NOT EXISTS new_members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    username TEXT NOT NULL,
    discriminator TEXT,
    guild_id TEXT NOT NULL,
    joined_at TIMESTAMP NOT NULL,
    messages_checked INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, guild_id)
);
"""

# Index for fast lookups by user and guild
CREATE_NEW_MEMBERS_INDEX_USER_GUILD = """
CREATE INDEX IF NOT EXISTS idx_user_guild
ON new_members(user_id, guild_id);
"""

# Index for querying members who haven't reached message check limit
CREATE_NEW_MEMBERS_INDEX_MESSAGES_CHECKED = """
CREATE INDEX IF NOT EXISTS idx_messages_checked
ON new_members(messages_checked);
"""

# Index for querying recent joins
CREATE_NEW_MEMBERS_INDEX_JOINED_AT = """
CREATE INDEX IF NOT EXISTS idx_joined_at
ON new_members(joined_at);
"""


# Table: flagged_messages
# Stores messages that were detected as scams for admin review
CREATE_FLAGGED_MESSAGES_TABLE = """
CREATE TABLE IF NOT EXISTS flagged_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id TEXT NOT NULL UNIQUE,
    user_id TEXT NOT NULL,
    username TEXT NOT NULL,
    guild_id TEXT NOT NULL,
    channel_id TEXT NOT NULL,
    message_content TEXT NOT NULL,
    scam_confidence REAL,
    scam_reason TEXT,
    red_flags TEXT,
    action_taken TEXT NOT NULL,
    admin_review_status TEXT DEFAULT 'pending',
    admin_reviewed_by TEXT,
    admin_reviewed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

# Index for querying pending admin reviews
CREATE_FLAGGED_MESSAGES_INDEX_ADMIN_REVIEW = """
CREATE INDEX IF NOT EXISTS idx_admin_review
ON flagged_messages(admin_review_status);
"""

# Index for querying flagged messages by user
CREATE_FLAGGED_MESSAGES_INDEX_USER = """
CREATE INDEX IF NOT EXISTS idx_user_flagged
ON flagged_messages(user_id);
"""

# Index for querying recent flagged messages
CREATE_FLAGGED_MESSAGES_INDEX_CREATED_AT = """
CREATE INDEX IF NOT EXISTS idx_flagged_created_at
ON flagged_messages(created_at);
"""


# Table: api_usage
# Tracks Hugging Face API usage for rate limiting and monitoring
CREATE_API_USAGE_TABLE = """
CREATE TABLE IF NOT EXISTS api_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_timestamp TIMESTAMP NOT NULL,
    response_time_ms INTEGER,
    success BOOLEAN NOT NULL,
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

# Index for rate limiting queries (recent requests)
CREATE_API_USAGE_INDEX_TIMESTAMP = """
CREATE INDEX IF NOT EXISTS idx_request_timestamp
ON api_usage(request_timestamp);
"""


# Table: bot_config
# Stores dynamic configuration values that can be updated without restart
CREATE_BOT_CONFIG_TABLE = """
CREATE TABLE IF NOT EXISTS bot_config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    description TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


# All table creation statements in order
ALL_TABLES = [
    CREATE_NEW_MEMBERS_TABLE,
    CREATE_NEW_MEMBERS_INDEX_USER_GUILD,
    CREATE_NEW_MEMBERS_INDEX_MESSAGES_CHECKED,
    CREATE_NEW_MEMBERS_INDEX_JOINED_AT,
    CREATE_FLAGGED_MESSAGES_TABLE,
    CREATE_FLAGGED_MESSAGES_INDEX_ADMIN_REVIEW,
    CREATE_FLAGGED_MESSAGES_INDEX_USER,
    CREATE_FLAGGED_MESSAGES_INDEX_CREATED_AT,
    CREATE_API_USAGE_TABLE,
    CREATE_API_USAGE_INDEX_TIMESTAMP,
    CREATE_BOT_CONFIG_TABLE,
]


# Default configuration values to insert on first run
DEFAULT_CONFIG_VALUES = [
    ("monitoring_window_hours", "24", "How many hours after joining to monitor messages"),
    ("scam_confidence_threshold", "0.70", "Minimum confidence score to flag as scam"),
    ("timeout_duration_minutes", "60", "Duration to timeout flagged users"),
    ("max_api_calls_per_minute", "15", "Rate limit for Hugging Face API calls"),
    ("max_messages_to_check", "5", "Maximum number of messages to check from new members"),
]
