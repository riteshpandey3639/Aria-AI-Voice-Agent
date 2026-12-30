import os
import unittest
from unittest.mock import patch

from backend.aria_engine import AriaProviderError, get_aria_response
from backend.main import ChatRequest, chat


class ChatProviderTests(unittest.TestCase):
    def test_missing_gemini_key_raises_a_provider_error(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(
                AriaProviderError,
                "GEMINI_API_KEY is not configured"
            ):
                get_aria_response("Tell me about Aura", "system prompt")

    def test_chat_reports_provider_failure_as_an_error_mode(self):
        with patch(
            "backend.main.database.get_manager_settings",
            return_value={
                "language": "auto",
                "tone": "friendly",
                "response_length": "short",
                "custom_instructions": "",
            },
        ), patch(
            "backend.main.get_aria_response",
            side_effect=AriaProviderError("Gemini request failed.")
        ):
            result = chat(ChatRequest(message="Tell me about Aura"))

        self.assertEqual(result["mode"], "provider-error")
        self.assertEqual(result["reason"], "Gemini request failed.")
        self.assertIn("temporarily unavailable", result["response"])


if __name__ == "__main__":
    unittest.main()
