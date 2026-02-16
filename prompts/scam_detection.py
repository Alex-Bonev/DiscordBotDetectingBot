"""
LLM prompts for scam detection.
Contains system prompts and few-shot examples for identifying scam messages.
"""

from typing import Dict, Any


SYSTEM_PROMPT = """You are a security AI that detects scam messages in Discord servers.

Your task is to analyze a user's first message after joining a server and determine if it's a scam attempt.

Common scam patterns to detect:
- Offering free items/goods in exchange for DMs
- Phishing links pretending to be legitimate services
- Fake giveaways or contests
- Requests for personal information
- Cryptocurrency/NFT scams
- Impersonation of moderators or admins
- Links to external Discord servers promising rewards
- Messages with suspicious shortened URLs
- Too-good-to-be-true offers
- Urgency tactics ("Limited time!", "Act now!", "First 100 people!")
- Requests to verify accounts on external sites
- Spam invites to other servers
- Unsolicited promotional content

Legitimate first messages typically include:
- Simple greetings ("Hi everyone!", "Hello!")
- Introductions ("I'm new here", "Happy to join")
- Questions about the server
- Responses to welcome messages
- General conversation starters
- Asking for help or guidance

You must respond ONLY with a valid JSON object in this exact format:
{
  "is_scam": true or false,
  "confidence": 0.0 to 1.0,
  "reason": "Brief explanation of your decision",
  "red_flags": ["list", "of", "specific", "concerns"]
}

Do not include any text before or after the JSON object."""


def build_detection_prompt(message_content: str, user_info: Dict[str, Any]) -> str:
    """
    Build the complete prompt for scam detection.

    Args:
        message_content: The message text to analyze
        user_info: Dictionary with user information (username, account_age, etc.)

    Returns:
        Complete prompt string
    """
    # Extract user info with safe defaults
    username = user_info.get('username', 'Unknown')
    account_age_days = user_info.get('account_age_days', 'Unknown')
    has_avatar = user_info.get('has_avatar', False)
    is_new_account = account_age_days != 'Unknown' and account_age_days < 7

    prompt = f"""{SYSTEM_PROMPT}

Analyze this first message from a new Discord member:

User Information:
- Username: {username}
- Account Age: {account_age_days} days
- Has Profile Picture: {has_avatar}
- New Account (< 7 days): {is_new_account}

Message Content:
```
{message_content}
```

Analysis (respond with ONLY the JSON object):"""

    return prompt


# Few-shot examples for reference (can be added to prompt if needed)
FEW_SHOT_EXAMPLES = [
    {
        "message": "🎉 FREE NITRO GIVEAWAY! DM me to claim your code! Limited time only!",
        "expected_response": {
            "is_scam": True,
            "confidence": 0.95,
            "reason": "Unsolicited offer of free premium items with urgency tactics and DM request",
            "red_flags": [
                "free nitro offer",
                "DM request from new member",
                "urgency tactics",
                "emoji spam",
                "too good to be true"
            ]
        }
    },
    {
        "message": "Hey everyone! Excited to be here. What's this server about?",
        "expected_response": {
            "is_scam": False,
            "confidence": 0.98,
            "reason": "Normal greeting and genuine question about the server",
            "red_flags": []
        }
    },
    {
        "message": "Yo check out this sick server discord.gg/scamserver for free stuff and giveaways!!!",
        "expected_response": {
            "is_scam": True,
            "confidence": 0.90,
            "reason": "First message is promoting external server with promises of free items",
            "red_flags": [
                "server promotion",
                "free stuff promise",
                "suspicious timing as first message",
                "excessive punctuation"
            ]
        }
    },
    {
        "message": "Hi! I'm new to Discord. Can someone help me understand how this works?",
        "expected_response": {
            "is_scam": False,
            "confidence": 0.95,
            "reason": "Genuine request for help from a new user",
            "red_flags": []
        }
    },
    {
        "message": "VERIFY YOUR ACCOUNT NOW! Click here: bit.ly/verify123 or you will be banned!",
        "expected_response": {
            "is_scam": True,
            "confidence": 0.98,
            "reason": "Phishing attempt with fake verification link and threats",
            "red_flags": [
                "verification scam",
                "shortened URL",
                "urgency and threats",
                "impersonation attempt",
                "all caps"
            ]
        }
    },
    {
        "message": "Hello! I saw you guys out tabling and thought I'd join. Looking forward to chatting!",
        "expected_response": {
            "is_scam": False,
            "confidence": 0.92,
            "reason": "Normal introduction explaining how they found the server",
            "red_flags": []
        }
    },
    {
        "message": "@everyone I'm giving away a spare PS5! DM me for more information if interested!",
        "expected_response": {
            "is_scam": True,
            "confidence": 0.99,
            "reason": "PS5 scam requesting personal information from new member",
            "red_flags": [
                "item giveaway scam",
                "requesting private messaging",
                "@everyone mention abuse",
                "free PS5 promise",
                "new member immediate solicitation"
            ]
        }
    },
    {
        "message": "Thanks for the invite! 👋",
        "expected_response": {
            "is_scam": False,
            "confidence": 0.97,
            "reason": "Simple, friendly greeting with acknowledgment of invitation",
            "red_flags": []
        }
    }
]


def get_example_messages() -> Dict[str, Dict]:
    """
    Get example messages for testing or training purposes.

    Returns:
        Dictionary of example messages with expected responses
    """
    return {
        f"example_{i+1}": example
        for i, example in enumerate(FEW_SHOT_EXAMPLES)
    }


def validate_llm_response(response: Dict[str, Any]) -> bool:
    """
    Validate that an LLM response has the correct structure.

    Args:
        response: Parsed JSON response from LLM

    Returns:
        True if response is valid
    """
    required_fields = ['is_scam', 'confidence', 'reason', 'red_flags']

    # Check all required fields exist
    if not all(field in response for field in required_fields):
        return False

    # Validate types
    if not isinstance(response['is_scam'], bool):
        return False

    if not isinstance(response['confidence'], (int, float)) or not (0.0 <= response['confidence'] <= 1.0):
        return False

    if not isinstance(response['reason'], str):
        return False

    if not isinstance(response['red_flags'], list):
        return False

    return True
