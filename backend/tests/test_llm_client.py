import json
import unittest
from io import BytesIO
from types import SimpleNamespace
from urllib.error import HTTPError
from unittest.mock import patch

from fastapi import HTTPException

from app.services.llm_client import generate_text


class LLMClientTests(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(
            AI_PROVIDER="gemini",
            GEMINI_API_KEY="test-key",
            GROQ_API_KEY="",
            GEMINI_MODEL="gemini-test-model",
            GROQ_MODEL="groq-test-model",
            AI_REQUEST_TIMEOUT_SECONDS=3,
            AI_MAX_RETRIES=0,
        )

    def test_gemini_response_returns_generated_text(self):
        response = BytesIO(
            json.dumps(
                {
                    "candidates": [
                        {"content": {"parts": [{"text": "Generated message"}]}}
                    ]
                }
            ).encode()
        )
        with (
            patch("app.services.llm_client.settings", self.settings),
            patch("app.services.llm_client.urlopen", return_value=response) as request,
        ):
            result = generate_text("Write a message")

        self.assertEqual(result, "Generated message")
        sent_request = request.call_args.args[0]
        self.assertEqual(sent_request.get_header("X-goog-api-key"), "test-key")
        self.assertEqual(request.call_args.kwargs["timeout"], 3)

    def test_provider_authentication_error_is_actionable(self):
        provider_error = HTTPError(
            "https://example.test",
            401,
            "Unauthorized",
            None,
            BytesIO(b""),
        )
        with (
            patch("app.services.llm_client.settings", self.settings),
            patch("app.services.llm_client.urlopen", side_effect=provider_error),
            self.assertRaises(HTTPException) as error,
        ):
            generate_text("Write a message")

        self.assertEqual(error.exception.status_code, 502)
        self.assertIn("rejected the configured API key", error.exception.detail)

    def test_unknown_model_error_identifies_model_configuration(self):
        provider_error = HTTPError(
            "https://example.test",
            404,
            "Not Found",
            None,
            BytesIO(b""),
        )
        with (
            patch("app.services.llm_client.settings", self.settings),
            patch("app.services.llm_client.urlopen", side_effect=provider_error),
            self.assertRaises(HTTPException) as error,
        ):
            generate_text("Write a message")

        self.assertEqual(error.exception.status_code, 502)
        self.assertIn("GEMINI_MODEL", error.exception.detail)

    def test_timeout_error_explains_provider_timeout(self):
        with (
            patch("app.services.llm_client.settings", self.settings),
            patch("app.services.llm_client.urlopen", side_effect=TimeoutError()),
            self.assertRaises(HTTPException) as error,
        ):
            generate_text("Write a message")

        self.assertEqual(error.exception.status_code, 504)
        self.assertIn("AI_REQUEST_TIMEOUT_SECONDS", error.exception.detail)

    def test_provider_unavailable_error_suggests_retry(self):
        provider_error = HTTPError(
            "https://example.test",
            503,
            "Service Unavailable",
            None,
            BytesIO(b""),
        )
        with (
            patch("app.services.llm_client.settings", self.settings),
            patch("app.services.llm_client.urlopen", side_effect=provider_error),
            self.assertRaises(HTTPException) as error,
        ):
            generate_text("Write a message")

        self.assertEqual(error.exception.status_code, 502)
        self.assertIn("selected model is temporarily unavailable", error.exception.detail)


if __name__ == "__main__":
    unittest.main()
