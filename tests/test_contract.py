"""Contract tests: each provider against its real SDK, offline.

The other provider tests replace the SDK client with ``MagicMock``, which
accepts any call and returns any shape, so they cannot notice when an SDK
renames a parameter or changes a response type. Here the real Anthropic,
OpenAI and Gemini clients run, with only the network swapped for an
``httpx2.MockTransport`` that answers in each API's wire format:

- the request side: every argument the provider passes must be accepted
  by the SDK, and the HTTP request it builds (path, headers, body) is
  checked;
- the response side: the SDKs parse the replies into their own types, with
  strict validation on (Anthropic, OpenAI), so a reply shape that no
  longer matches the SDK fails here first;
- errors: real HTTP error statuses go through the SDK's exceptions to the
  provider's ``ProviderError``.

No key, no network, no cost. The replies are minimal but complete
examples of each API's documented format.
"""

import base64
import json

import anthropic
import httpx2
import openai
import pytest
from google import genai
from google.genai import types as genai_types

from providers import ProviderError, ProviderSettings
from providers.claude import FALLBACK_BETA, ClaudeProvider
from providers.gemini import GeminiProvider
from providers.openai_provider import OpenAIProvider

pytestmark = [pytest.mark.contract, pytest.mark.integration]

PDF = b"%PDF-1.7 contract test"
SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}}
REPLY = {"ok": True}
FAKE_KEYS = {
    "anthropic": "sk-ant-contract-not-a-real-key",
    "openai": "sk-contract-not-a-real-key",
    "gemini": "AIza-contract-not-a-real-key",
}


class Wire:
    """A mock transport that records requests and replies from a queue."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        return self.responses.pop(0)

    def client(self):
        return httpx2.Client(transport=httpx2.MockTransport(self))

    @property
    def body(self):
        return json.loads(self.requests[-1].content)


def _done(progress):
    return next(p for p in reversed(progress) if p.stage == "done")


# ---- Anthropic (streaming Messages API, beta) ------------------------------


def _sse(events):
    return "".join(
        f"event: {event['type']}\ndata: {json.dumps(event)}\n\n"
        for event in events
    )


def claude_stream(model="claude-opus-5-5", stop_reason="end_turn"):
    """A Messages API event stream: thinking, then the JSON reply."""
    text = json.dumps(REPLY)
    return httpx2.Response(
        200,
        headers={"content-type": "text/event-stream"},
        text=_sse(
            [
                {
                    "type": "message_start",
                    "message": {
                        "id": "msg_contract",
                        "type": "message",
                        "role": "assistant",
                        "model": model,
                        "content": [],
                        "stop_reason": None,
                        "stop_sequence": None,
                        "usage": {"input_tokens": 1200, "output_tokens": 1},
                    },
                },
                {
                    "type": "content_block_start",
                    "index": 0,
                    "content_block": {
                        "type": "thinking",
                        "thinking": "",
                        "signature": "",
                    },
                },
                {
                    "type": "content_block_delta",
                    "index": 0,
                    "delta": {
                        "type": "thinking_delta",
                        "thinking": "Reading the paper.",
                    },
                },
                {
                    "type": "content_block_delta",
                    "index": 0,
                    "delta": {"type": "signature_delta", "signature": "sig"},
                },
                {"type": "content_block_stop", "index": 0},
                {
                    "type": "content_block_start",
                    "index": 1,
                    "content_block": {"type": "text", "text": ""},
                },
                {
                    "type": "content_block_delta",
                    "index": 1,
                    "delta": {"type": "text_delta", "text": text[:5]},
                },
                {
                    "type": "content_block_delta",
                    "index": 1,
                    "delta": {"type": "text_delta", "text": text[5:]},
                },
                {"type": "content_block_stop", "index": 1},
                {
                    "type": "message_delta",
                    "delta": {
                        "stop_reason": stop_reason,
                        "stop_sequence": None,
                    },
                    "usage": {"output_tokens": 345},
                },
                {"type": "message_stop"},
            ]
        ),
    )


def api_error(status, message="contract error", kind="api_error"):
    """An error body in the shape Anthropic and OpenAI both use."""
    return httpx2.Response(
        status,
        json={
            "type": "error",
            "error": {"type": kind, "message": message, "code": None},
        },
    )


def claude(wire, **options):
    client = anthropic.Anthropic(
        api_key=FAKE_KEYS["anthropic"],
        http_client=wire.client(),
        max_retries=0,
        _strict_response_validation=True,
    )
    settings = ProviderSettings(
        name="anthropic", model="claude-opus-5-5", api_key_env=("KEY",)
    )
    return ClaudeProvider(settings, client=client, **options)


class TestAnthropicContract:
    def test_request_reaches_the_sdk_and_reply_parses(self):
        wire = Wire(claude_stream())
        progress = []
        result = claude(wire).generate_json(
            "Convert it.",
            schema=SCHEMA,
            system="You write notebooks.",
            pdf=PDF,
            on_progress=progress.append,
        )
        assert result == REPLY

        request = wire.requests[0]
        assert request.method == "POST"
        assert request.url.path == "/v1/messages"
        assert FALLBACK_BETA in request.headers["anthropic-beta"]
        body = wire.body
        assert body["stream"] is True
        assert body["model"] == "claude-opus-5-5"
        assert body["system"] == "You write notebooks."
        assert body["output_config"]["format"] == {
            "type": "json_schema",
            "schema": SCHEMA,
        }
        document, prompt = body["messages"][0]["content"]
        assert document["source"]["media_type"] == "application/pdf"
        assert base64.b64decode(document["source"]["data"]) == PDF
        assert prompt == {"type": "text", "text": "Convert it."}

        done = _done(progress)
        assert done.usage == {
            "input_tokens": 1200,
            "output_tokens": 345,
            "total_tokens": 1545,
        }
        assert done.served["model"] == "claude-opus-5-5"
        assert done.thinking == "Reading the paper."

    @pytest.mark.security
    def test_key_goes_only_in_the_auth_header(self):
        wire = Wire(claude_stream())
        claude(wire).generate_json("Convert it.", schema=SCHEMA)
        request = wire.requests[0]
        key = FAKE_KEYS["anthropic"]
        headers = [v for k, v in request.headers.items() if key in v]
        assert len(headers) == 1
        assert key not in str(request.url)
        assert key not in request.content.decode()

    def test_fast_mode_rate_limit_falls_back_to_standard(self):
        wire = Wire(api_error(429, kind="rate_limit_error"), claude_stream())
        progress = []
        result = claude(wire, speed="fast").generate_json(
            "Convert it.", schema=SCHEMA, on_progress=progress.append
        )
        assert result == REPLY
        first, second = (json.loads(r.content) for r in wire.requests)
        assert first["speed"] == "fast"
        assert "speed" not in second
        assert _done(progress).served["speed_fallback"] is True

    def test_cut_off_reply_is_reported(self):
        wire = Wire(claude_stream(stop_reason="max_tokens"))
        with pytest.raises(ProviderError, match="cut off"):
            claude(wire).generate_json("Convert it.", schema=SCHEMA)

    @pytest.mark.parametrize(
        ("status", "kind", "retryable", "message"),
        [
            (401, "authentication_error", False, "rejected the API key"),
            (429, "rate_limit_error", True, "rate limit"),
            (529, "overloaded_error", True, "API error 529"),
            (400, "invalid_request_error", False, "API error 400"),
        ],
    )
    def test_http_errors_become_provider_errors(
        self, status, kind, retryable, message
    ):
        wire = Wire(api_error(status, kind=kind))
        with pytest.raises(ProviderError, match=message) as caught:
            claude(wire).generate_json("Convert it.", schema=SCHEMA)
        assert caught.value.retryable is retryable


# ---- OpenAI (Responses API) ------------------------------------------------


def openai_response(status="completed", incomplete=None, content=None):
    """A Responses API reply with every field the SDK requires."""
    return httpx2.Response(
        200,
        json={
            "id": "resp_contract",
            "object": "response",
            "created_at": 1764000000,
            "status": status,
            "model": "gpt-6-2026-05-01",
            "output": [
                {
                    "type": "message",
                    "id": "msg_contract",
                    "status": "completed",
                    "role": "assistant",
                    "content": content
                    or [
                        {
                            "type": "output_text",
                            "text": json.dumps(REPLY),
                            "annotations": [],
                        }
                    ],
                }
            ],
            "parallel_tool_calls": True,
            "tool_choice": "auto",
            "tools": [],
            "usage": {
                "input_tokens": 1200,
                "output_tokens": 345,
                "total_tokens": 1545,
                "input_tokens_details": {
                    "cached_tokens": 0,
                    "cache_write_tokens": 0,
                },
                "output_tokens_details": {"reasoning_tokens": 100},
            },
            "error": None,
            "incomplete_details": incomplete,
            "instructions": None,
            "metadata": {},
            "temperature": 1.0,
            "top_p": 1.0,
        },
    )


def gpt(wire, **options):
    client = openai.OpenAI(
        api_key=FAKE_KEYS["openai"],
        http_client=wire.client(),
        max_retries=0,
        _strict_response_validation=True,
    )
    settings = ProviderSettings(
        name="openai",
        model="gpt-6",
        api_key_env=("KEY",),
        options=options,
    )
    return OpenAIProvider(settings, client=client)


class TestOpenAIContract:
    def test_request_reaches_the_sdk_and_reply_parses(self):
        wire = Wire(openai_response())
        progress = []
        result = gpt(wire, effort="low", max_tokens="9000").generate_json(
            "Convert it.",
            schema=SCHEMA,
            system="You write notebooks.",
            pdf=PDF,
            on_progress=progress.append,
        )
        assert result == REPLY

        request = wire.requests[0]
        assert request.method == "POST"
        assert request.url.path == "/v1/responses"
        body = wire.body
        assert body["model"] == "gpt-6"
        assert body["instructions"] == "You write notebooks."
        assert body["reasoning"] == {"effort": "low"}
        assert body["max_output_tokens"] == 9000
        assert body["text"]["format"]["type"] == "json_schema"
        assert body["text"]["format"]["schema"] == SCHEMA
        pdf_part, prompt = body["input"][0]["content"]
        encoded = pdf_part["file_data"].removeprefix(
            "data:application/pdf;base64,"
        )
        assert base64.b64decode(encoded) == PDF
        assert prompt == {"type": "input_text", "text": "Convert it."}

        done = _done(progress)
        assert done.usage["total_tokens"] == 1545
        assert done.served["model"] == "gpt-6-2026-05-01"

    @pytest.mark.security
    def test_paper_is_not_stored_and_key_only_in_auth_header(self):
        wire = Wire(openai_response())
        gpt(wire).generate_json("Convert it.", schema=SCHEMA, pdf=PDF)
        request = wire.requests[0]
        assert wire.body["store"] is False
        key = FAKE_KEYS["openai"]
        assert request.headers["authorization"] == f"Bearer {key}"
        assert key not in str(request.url)
        assert key not in request.content.decode()

    def test_cut_off_reply_is_reported(self):
        wire = Wire(
            openai_response(
                status="incomplete",
                incomplete={"reason": "max_output_tokens"},
            )
        )
        with pytest.raises(ProviderError, match="cut off"):
            gpt(wire).generate_json("Convert it.", schema=SCHEMA)

    def test_refusal_is_reported(self):
        refusal = [{"type": "refusal", "refusal": "Not this paper."}]
        wire = Wire(openai_response(content=refusal))
        with pytest.raises(ProviderError, match="Not this paper"):
            gpt(wire).generate_json("Convert it.", schema=SCHEMA)

    @pytest.mark.parametrize(
        ("status", "retryable", "message"),
        [
            (401, False, "rejected the API key"),
            (429, True, "rate limit"),
            (503, True, "API error 503"),
            (400, False, "API error 400"),
        ],
    )
    def test_http_errors_become_provider_errors(
        self, status, retryable, message
    ):
        wire = Wire(api_error(status))
        with pytest.raises(ProviderError, match=message) as caught:
            gpt(wire).generate_json("Convert it.", schema=SCHEMA)
        assert caught.value.retryable is retryable


# ---- Gemini (generateContent) ----------------------------------------------


def gemini_response(finish_reason="STOP", text=None):
    """A generateContent reply (the REST API's camelCase JSON)."""
    return httpx2.Response(
        200,
        json={
            "candidates": [
                {
                    "content": {
                        "parts": [{"text": text or json.dumps(REPLY)}],
                        "role": "model",
                    },
                    "finishReason": finish_reason,
                    "index": 0,
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 1200,
                "candidatesTokenCount": 345,
                "totalTokenCount": 1545,
            },
            "modelVersion": "gemini-3.8-pro",
        },
    )


def gemini_error(status, message="contract error"):
    return httpx2.Response(
        status,
        json={"error": {"code": status, "message": message, "status": "X"}},
    )


def gemini(wire):
    client = genai.Client(
        api_key=FAKE_KEYS["gemini"],
        http_options=genai_types.HttpOptions(httpx_client=wire.client()),
    )
    settings = ProviderSettings(
        name="gemini", model="gemini-3.8-pro", api_key_env=("KEY",)
    )
    return GeminiProvider(settings, client=client)


class TestGeminiContract:
    def test_request_reaches_the_sdk_and_reply_parses(self):
        wire = Wire(gemini_response())
        progress = []
        result = gemini(wire).generate_json(
            "Convert it.",
            schema=SCHEMA,
            system="You write notebooks.",
            pdf=PDF,
            on_progress=progress.append,
        )
        assert result == REPLY

        request = wire.requests[0]
        assert request.method == "POST"
        assert request.url.path.endswith(
            "/models/gemini-3.8-pro:generateContent"
        )
        body = wire.body
        config = body["generationConfig"]
        assert config["responseMimeType"] == "application/json"
        assert config["responseJsonSchema"] == SCHEMA
        system = body["systemInstruction"]["parts"][0]["text"]
        assert system == "You write notebooks."
        parts = body["contents"][0]["parts"]
        inline = next(p["inlineData"] for p in parts if "inlineData" in p)
        # The SDK sends "mime_type"; the REST API accepts either spelling.
        mime = inline.get("mimeType", inline.get("mime_type"))
        assert mime == "application/pdf"
        assert base64.b64decode(inline["data"]) == PDF
        assert {"text": "Convert it."} in parts

        done = _done(progress)
        assert done.usage["total_tokens"] == 1545
        assert done.served["model"] == "gemini-3.8-pro"

    @pytest.mark.security
    def test_key_goes_only_in_the_api_key_header(self):
        wire = Wire(gemini_response())
        gemini(wire).generate_json("Convert it.", schema=SCHEMA)
        request = wire.requests[0]
        key = FAKE_KEYS["gemini"]
        assert request.headers["x-goog-api-key"] == key
        assert key not in str(request.url)
        assert key not in request.content.decode()

    def test_cut_off_reply_is_reported(self):
        wire = Wire(gemini_response(finish_reason="MAX_TOKENS"))
        with pytest.raises(ProviderError, match="cut off"):
            gemini(wire).generate_json("Convert it.", schema=SCHEMA)

    @pytest.mark.parametrize(
        ("status", "retryable"), [(429, True), (503, True), (400, False)]
    )
    def test_http_errors_become_provider_errors(self, status, retryable):
        wire = Wire(gemini_error(status))
        with pytest.raises(ProviderError, match=f"error {status}") as caught:
            gemini(wire).generate_json("Convert it.", schema=SCHEMA)
        assert caught.value.retryable is retryable
