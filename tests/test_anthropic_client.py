import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src import anthropic_client
from src.classifier import ClassificationResult, classify_message
from src.reply_generator import generate_reply


class FakeMessages:
    def __init__(self, payload, stop_reason="tool_use"):
        self.payload, self.stop_reason, self.calls = payload, stop_reason, []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        block = SimpleNamespace(type="tool_use", name=anthropic_client.TOOL_NAME, input=self.payload)
        return SimpleNamespace(content=[SimpleNamespace(type="thinking"), block],
                               stop_reason=self.stop_reason,
                               usage=SimpleNamespace(input_tokens=120, output_tokens=15))


class FakeClient:
    def __init__(self, payload, stop_reason="tool_use"):
        self.messages = FakeMessages(payload, stop_reason)


class AnthropicClientTests(unittest.TestCase):
    def test_request_shape_and_parsing(self):
        fake = FakeClient({"message_id": "M001", "intent": "price_question"})
        with patch.object(anthropic_client, "get_client", return_value=fake):
            result, usage = classify_message("M001", "price kya hai", "SYSTEM PROMPT", "claude-haiku-5-5")
        self.assertEqual(result, {"message_id": "M001", "intent": "price_question"})
        self.assertEqual(usage, {"input_tokens": 120, "output_tokens": 15, "model_calls": 1})
        call = fake.messages.calls[0]
        self.assertEqual(call["system"], "SYSTEM PROMPT")
        self.assertEqual(call["tool_choice"], {"type": "tool", "name": anthropic_client.TOOL_NAME})
        self.assertEqual(call["thinking"], {"type": "disabled"})
        self.assertNotIn("temperature", call)
        self.assertEqual(call["messages"][-1]["role"], "user")
        self.assertIn("price kya hai", call["messages"][0]["content"])
        enum = call["tools"][0]["input_schema"]["properties"]["intent"]["enum"]
        self.assertEqual(len(enum), 8)

    def test_invalid_intent_rejected(self):
        fake = FakeClient({"message_id": "M001", "intent": "made_up"})
        with patch.object(anthropic_client, "get_client", return_value=fake):
            with self.assertRaises(Exception):
                classify_message("M001", "hi", "P", "m")

    def test_refusal_and_truncation_raise(self):
        for reason in ("refusal", "max_tokens"):
            fake = FakeClient({"message_id": "M001", "intent": "price_question"}, stop_reason=reason)
            with patch.object(anthropic_client, "get_client", return_value=fake):
                with self.assertRaises(ValueError):
                    anthropic_client.generate_json("m", "s", "u", ClassificationResult)

    def test_stop_reply_needs_no_api_call(self):
        reply, usage = generate_reply("M004", "stop_messages", "mat bhejo message baar baar", "P")
        self.assertEqual(usage["model_calls"], 0)
        self.assertEqual(reply, "Aapko messages se unsubscribe kar diya gaya hai.")


if __name__ == "__main__":
    unittest.main()
