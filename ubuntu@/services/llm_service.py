"""
Hugging Face API integration for scam detection.
Handles LLM API calls with rate limiting and error handling.
"""

import json
import asyncio
from datetime import datetime
from typing import Dict, Any, Optional

import aiohttp

from config.settings import config
from services.rate_limiter import get_rate_limiter
from prompts.scam_detection import build_detection_prompt, validate_llm_response
from database.queries import log_api_call
from utils.logger import get_logger

logger = get_logger(__name__)


class LLMService:
    """Service for interacting with Hugging Face Inference API."""

    def __init__(self):
        """Initialize the LLM service."""
        self.api_token = config.HUGGINGFACE_API_TOKEN
        self.model = config.HUGGINGFACE_MODEL
        self.timeout = config.API_TIMEOUT_SECONDS
        self.rate_limiter = get_rate_limiter()

        # Hugging Face Router API endpoint (OpenAI-compatible)
        self.api_url = "https://router.huggingface.co/v1/chat/completions"

        logger.info(f"LLM Service initialized with model: {self.model}")

    async def detect_scam(
        self,
        message_content: str,
        user_info: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Detect if a message is a scam using the LLM.

        Args:
            message_content: The message text to analyze
            user_info: Dictionary with user information

        Returns:
            Dictionary with detection results or None if API call fails
            {
                'is_scam': bool,
                'confidence': float (0.0-1.0),
                'reason': str,
                'red_flags': list[str]
            }
        """
        # Build the detection prompt
        prompt = build_detection_prompt(message_content, user_info)

        # Acquire rate limit permission
        await self.rate_limiter.acquire()

        # Make API call
        start_time = datetime.now()
        response = await self._call_api(prompt)
        response_time_ms = int((datetime.now() - start_time).total_seconds() * 1000)

        # Log the API call
        if response is not None:
            await log_api_call(success=True, response_time_ms=response_time_ms)
            self.rate_limiter.report_success()
        else:
            await log_api_call(success=False, error_message="API call failed")
            self.rate_limiter.report_failure()

        return response

    async def _call_api(self, prompt: str, retries: int = 3) -> Optional[Dict[str, Any]]:
        """
        Make an API call to Hugging Face with retries.

        Args:
            prompt: The prompt to send to the LLM
            retries: Number of retries on failure

        Returns:
            Parsed response dictionary or None on failure
        """
        headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json"
        }

        # Prepare the payload for chat completions API (OpenAI-compatible format)
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "max_tokens": 500,
            "temperature": 0.3  # Lower temperature for more consistent responses
        }

        for attempt in range(retries):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        self.api_url,
                        headers=headers,
                        json=payload,
                        timeout=aiohttp.ClientTimeout(total=self.timeout)
                    ) as response:
                        # Check for rate limiting
                        if response.status == 429:
                            logger.warning("Hit Hugging Face rate limit, waiting...")
                            await asyncio.sleep(5)
                            continue

                        # Check for model loading
                        if response.status == 503:
                            logger.info("Model is loading on Hugging Face, waiting...")
                            await asyncio.sleep(20)  # Models can take ~20s to load
                            continue

                        # Check for success
                        if response.status != 200:
                            error_text = await response.text()
                            logger.error(
                                f"API call failed with status {response.status}: {error_text}"
                            )
                            continue

                        # Parse response
                        response_data = await response.json()
                        return self._parse_response(response_data, prompt)

            except asyncio.TimeoutError:
                logger.warning(f"API call timed out (attempt {attempt + 1}/{retries})")
                if attempt < retries - 1:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff

            except aiohttp.ClientError as e:
                logger.error(f"API client error (attempt {attempt + 1}/{retries}): {e}")
                if attempt < retries - 1:
                    await asyncio.sleep(2 ** attempt)

            except Exception as e:
                logger.error(f"Unexpected error during API call: {e}")
                break

        logger.error(f"API call failed after {retries} attempts")
        return None

    def _parse_response(
        self,
        response_data: Any,
        original_prompt: str
    ) -> Optional[Dict[str, Any]]:
        """
        Parse the API response and extract the JSON result.

        Args:
            response_data: Raw response from API
            original_prompt: The original prompt (for debugging)

        Returns:
            Parsed detection result or None if parsing fails
        """
        try:
            # Handle OpenAI-compatible chat completions response format
            if not isinstance(response_data, dict):
                logger.error(f"Unexpected response format: {type(response_data)}")
                return None

            # Extract the message content from choices
            choices = response_data.get("choices", [])
            if not choices:
                logger.error("No choices in response")
                logger.debug(f"Response data: {response_data}")
                return None

            message = choices[0].get("message", {})
            generated_text = message.get("content", "")

            if not generated_text:
                logger.error("No content in message")
                return None

            # Clean the generated text
            generated_text = generated_text.strip()

            # Try to find JSON in the response
            json_start = generated_text.find('{')
            json_end = generated_text.rfind('}') + 1

            if json_start == -1 or json_end == 0:
                logger.error("No JSON found in response")
                logger.debug(f"Response text: {generated_text[:200]}")
                return None

            json_str = generated_text[json_start:json_end]

            # Parse JSON
            result = json.loads(json_str)

            # Validate structure
            if not validate_llm_response(result):
                logger.error(f"Invalid response structure: {result}")
                return None

            logger.debug(
                f"Successfully parsed response: is_scam={result['is_scam']}, "
                f"confidence={result['confidence']}"
            )

            return result

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON from response: {e}")
            logger.debug(f"Generated text: {generated_text[:200] if 'generated_text' in locals() else 'N/A'}")
            return None

        except Exception as e:
            logger.error(f"Unexpected error parsing response: {e}")
            return None

    async def test_connection(self) -> bool:
        """
        Test the connection to Hugging Face API.

        Returns:
            True if connection is successful
        """
        test_prompt = build_detection_prompt(
            "Hello everyone!",
            {"username": "TestUser", "account_age_days": 30, "has_avatar": True}
        )

        logger.info("Testing Hugging Face API connection...")
        result = await self._call_api(test_prompt, retries=1)

        if result:
            logger.info("API connection test successful!")
            return True
        else:
            logger.error("API connection test failed!")
            return False


# Global LLM service instance
_llm_service: Optional[LLMService] = None


def get_llm_service() -> LLMService:
    """
    Get the global LLM service instance.

    Returns:
        LLMService instance
    """
    global _llm_service

    if _llm_service is None:
        _llm_service = LLMService()

    return _llm_service
