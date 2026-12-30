import asyncio
import os
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlencode

from fastapi import HTTPException, Request
from pydantic import ValidationError
from twilio.request_validator import RequestValidator

from backend.main import (
    ChatRequest,
    OutboundPhoneCallRequest,
    hangup_outbound_phone_call,
    start_outbound_phone_call,
    twilio_call_turn,
    twilio_incoming_call,
)
from backend.twilio_voice import (
    build_gather_response,
    build_hangup_response,
    choose_speech_language,
    validate_twilio_signature,
)


def make_twilio_request(path, parameters, token, query=""):
    public_url = f"https://demo.example{path}{query}"
    signature = RequestValidator(token).compute_signature(
        public_url,
        parameters
    )
    body = urlencode(parameters).encode("utf-8")
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": path,
        "raw_path": path.encode("utf-8"),
        "query_string": query.lstrip("?").encode("utf-8"),
        "root_path": "",
        "headers": [
            (b"host", b"demo.example"),
            (b"content-type", b"application/x-www-form-urlencoded"),
            (b"x-twilio-signature", signature.encode("utf-8")),
        ],
        "client": ("127.0.0.1", 12345),
        "server": ("demo.example", 443),
    }

    async def receive():
        return {
            "type": "http.request",
            "body": body,
            "more_body": False,
        }

    return Request(scope, receive)


class TwilioVoiceTests(unittest.TestCase):
    def test_manager_language_selects_supported_speech_language(self):
        self.assertEqual(choose_speech_language("Hindi"), "hi-IN")
        self.assertEqual(choose_speech_language("English"), "en-IN")
        self.assertEqual(choose_speech_language("Hinglish"), "en-IN")
        self.assertEqual(choose_speech_language("auto"), "en-IN")

    def test_unsupported_configured_language_uses_safe_default(self):
        self.assertEqual(
            choose_speech_language("auto", "unsupported"),
            "en-IN"
        )

    def test_gather_response_routes_to_next_turn_and_escapes_prompt(self):
        twiml = build_gather_response(
            "https://demo.example",
            "en-IN",
            "Aria says <hello> & welcome."
        )

        self.assertIn("Aria says &lt;hello&gt; &amp; welcome.", twiml)
        self.assertIn(
            'action="https://demo.example/telephony/twilio/turn?no_input=0"',
            twiml
        )
        self.assertIn('input="speech"', twiml)

    def test_empty_input_retry_has_bounded_attempt_flag(self):
        twiml = build_gather_response(
            "https://demo.example",
            "hi-IN",
            "Sorry, I did not catch that.",
            retry=True
        )

        self.assertIn("no_input=1", twiml)

    def test_hangup_response_ends_the_call(self):
        twiml = build_hangup_response("en-IN", "Goodbye.")

        self.assertIn("<Hangup", twiml)
        self.assertIn("Goodbye.", twiml)

    def test_twilio_signature_is_checked_against_url_and_parameters(self):
        token = "test-auth-token"
        url = "https://demo.example/telephony/twilio/voice"
        parameters = {"CallSid": "CA123", "CallStatus": "ringing"}
        signature = RequestValidator(token).compute_signature(
            url,
            parameters
        )

        self.assertTrue(
            validate_twilio_signature(url, parameters, signature, token)
        )
        self.assertFalse(
            validate_twilio_signature(
                url,
                parameters,
                signature,
                "different-token"
            )
        )

    def test_incoming_call_creates_call_and_returns_gather_twiml(self):
        token = "test-auth-token"
        request = make_twilio_request(
            "/telephony/twilio/voice",
            {"CallSid": "CA123"},
            token
        )

        with patch.dict(os.environ, {
            "TWILIO_AUTH_TOKEN": token,
            "PUBLIC_BASE_URL": "https://demo.example",
        }):
            with patch(
                "backend.main.database.get_manager_settings",
                return_value={"language": "auto"}
            ), patch(
                "backend.main.database.get_call_details",
                return_value=None
            ), patch(
                "backend.main.database.start_call"
            ) as start_call, patch(
                "backend.main.database.add_call_message"
            ) as add_message:
                response = asyncio.run(twilio_incoming_call(request))

        self.assertEqual(response.status_code, 200)
        self.assertIn("application/xml", response.headers["content-type"])
        self.assertIn("input=\"speech\"", response.body.decode("utf-8"))
        start_call.assert_called_once_with("TWILIO-CA123", language="en-IN")
        add_message.assert_called_once()

    def test_incoming_call_rejects_invalid_provider_signature(self):
        request = make_twilio_request(
            "/telephony/twilio/voice",
            {"CallSid": "CA123"},
            "other-token"
        )

        with patch.dict(os.environ, {
            "TWILIO_AUTH_TOKEN": "test-auth-token",
            "PUBLIC_BASE_URL": "https://demo.example",
        }):
            with self.assertRaises(HTTPException) as error:
                asyncio.run(twilio_incoming_call(request))

        self.assertEqual(error.exception.status_code, 403)

    def test_phone_speech_turn_reuses_existing_chat_flow(self):
        token = "test-auth-token"
        request = make_twilio_request(
            "/telephony/twilio/turn",
            {
                "CallSid": "CA123",
                "SpeechResult": "What is the delivery charge?",
            },
            token,
            query="?no_input=0"
        )
        call_details = {"call": {"language": "en-IN"}}

        with patch.dict(os.environ, {
            "TWILIO_AUTH_TOKEN": token,
            "PUBLIC_BASE_URL": "https://demo.example",
        }):
            with patch(
                "backend.main.database.get_call_details",
                return_value=call_details
            ), patch(
                "backend.main.database.add_call_message"
            ) as add_message, patch(
                "backend.main.chat",
                return_value={
                    "response": "Delivery costs fifty rupees below 499."
                }
            ) as chat:
                response = asyncio.run(twilio_call_turn(request))

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Delivery costs fifty rupees below 499.",
            response.body.decode("utf-8")
        )
        chat.assert_called_once()
        self.assertEqual(
            chat.call_args.args[0],
            ChatRequest(message="What is the delivery charge?")
        )
        self.assertEqual(add_message.call_count, 2)

    def test_outbound_phone_number_requires_e164_format(self):
        with self.assertRaises(ValidationError):
            OutboundPhoneCallRequest(phone_number="4155550123")

    def test_outbound_call_requires_private_api_key(self):
        request = OutboundPhoneCallRequest(
            phone_number="+14155550123"
        )

        with patch.dict(os.environ, {
            "ARIA_PHONE_API_KEY": "expected-key",
        }, clear=True):
            with self.assertRaises(HTTPException) as error:
                asyncio.run(
                    start_outbound_phone_call(request, "Bearer wrong-key")
                )

        self.assertEqual(error.exception.status_code, 401)

    def test_outbound_call_uses_twilio_and_returns_call_identifier(self):
        call_sid = "CA" + ("a" * 32)
        call = Mock(sid=call_sid, status="queued")
        twilio_client = Mock()
        twilio_client.calls.create.return_value = call
        account_sid = "AC" + ("b" * 32)
        request = OutboundPhoneCallRequest(
            phone_number="+14155550123"
        )

        with patch.dict(os.environ, {
            "ARIA_PHONE_API_KEY": "demo-api-key",
            "TWILIO_ACCOUNT_SID": account_sid,
            "TWILIO_AUTH_TOKEN": "demo-auth-token",
            "TWILIO_PHONE_NUMBER": "+14155550100",
            "PUBLIC_BASE_URL": "https://demo.example",
        }):
            with patch(
                "backend.main.Client",
                return_value=twilio_client
            ):
                result = asyncio.run(
                    start_outbound_phone_call(
                        request,
                        "Bearer demo-api-key"
                    )
                )

        self.assertEqual(result["call_sid"], call_sid)
        self.assertEqual(result["call_id"], f"TWILIO-{call_sid}")
        twilio_client.calls.create.assert_called_once_with(
            to="+14155550123",
            from_="+14155550100",
            url="https://demo.example/telephony/twilio/voice",
            method="POST",
            status_callback="https://demo.example/telephony/twilio/status",
            status_callback_method="POST",
            status_callback_event=[
                "initiated",
                "ringing",
                "answered",
                "completed",
            ]
        )

    def test_phone_end_call_hangs_up_twilio_call(self):
        call_sid = "CA" + ("c" * 32)
        twilio_client = Mock()
        twilio_client.calls.return_value.update.return_value = Mock(
            status="completed"
        )
        account_sid = "AC" + ("d" * 32)

        with patch.dict(os.environ, {
            "ARIA_PHONE_API_KEY": "demo-api-key",
            "TWILIO_ACCOUNT_SID": account_sid,
            "TWILIO_AUTH_TOKEN": "demo-auth-token",
            "TWILIO_PHONE_NUMBER": "+14155550100",
        }):
            with patch(
                "backend.main.Client",
                return_value=twilio_client
            ), patch(
                "backend.main.database.get_call_details",
                return_value=None
            ):
                result = asyncio.run(
                    hangup_outbound_phone_call(
                        call_sid,
                        "Bearer demo-api-key"
                    )
                )

        self.assertTrue(result["success"])
        twilio_client.calls.assert_called_once_with(call_sid)
        twilio_client.calls.return_value.update.assert_called_once_with(
            status="completed"
        )


if __name__ == "__main__":
    unittest.main()
