import time
import json
import anthropic
from src.config import API_KEY, MAX_OUTPUT_TOKENS

_client = None
TOOL_NAME = "submit_result"


def get_client():
    global _client
    if not API_KEY:
        raise RuntimeError("ANTHROPIC_API_KEY is missing. Add it to your .env file.")
    if _client is None:
        # max_retries=0: retries are handled by call_with_retries below so behaviour is visible in logs.
        _client = anthropic.Anthropic(api_key=API_KEY, max_retries=0)
    return _client


def call_with_retries(callable_fn, attempts=4):
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            return callable_fn()
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError,
                anthropic.NotFoundError, anthropic.BadRequestError) as exc:
            # Not retryable: bad key, bad model name, bad request.
            raise RuntimeError(f"Anthropic call failed (non-retryable): {exc}") from exc
        except Exception as exc:
            last_error = exc
            if attempt == attempts:
                break
            delay = min(2 ** attempt, 16)
            print(f"[RETRY] API attempt {attempt} failed: {exc}. Waiting {delay}s")
            time.sleep(delay)
    raise RuntimeError(f"Anthropic call failed after {attempts} attempts: {last_error}") from last_error


def usage_from_response(response):
    usage = getattr(response, "usage", None)
    if usage is None:
        return {"input_tokens": 0, "output_tokens": 0, "model_calls": 1}
    return {
        "input_tokens": int(getattr(usage, "input_tokens", 0) or 0),
        "output_tokens": int(getattr(usage, "output_tokens", 0) or 0),
        "model_calls": 1,
    }


def generate_json(model, system_prompt, user_content, schema):
    """Call Claude and force a schema-valid JSON object via a forced tool call.

    system_prompt: trusted instructions (prompt file + policy).
    user_content:  untrusted customer data (JSON string).
    schema:        a pydantic model class; its JSON schema becomes the tool input_schema.
    Returns (raw_json_string, usage_dict).
    """
    client = get_client()
    tool = {
        "name": TOOL_NAME,
        "description": "Submit the final structured result. Always call this tool exactly once.",
        "input_schema": schema.model_json_schema(),
    }
    response = call_with_retries(lambda: client.messages.create(
        model=model,
        max_tokens=MAX_OUTPUT_TOKENS,
        # NOTE: temperature/top_p/top_k are intentionally omitted: Claude Haiku 5.5 can return a 400 for them.
        # Adaptive thinking is on by default on Haiku 5.5; a forced tool call is a simple extraction task,
        # so thinking is disabled (cheaper, and compatible with tool_choice forcing).
        thinking={"type": "disabled"},
        system=system_prompt,
        messages=[{"role": "user", "content": user_content}],
        tools=[tool],
        tool_choice={"type": "tool", "name": TOOL_NAME},
    ))
    stop_reason = getattr(response, "stop_reason", None)
    if stop_reason == "refusal":
        raise ValueError("Claude declined this request (stop_reason=refusal); needs manual review")
    if stop_reason == "max_tokens":
        raise ValueError("Claude response was truncated (max_tokens reached)")
    for block in response.content:
        if getattr(block, "type", None) == "tool_use" and block.name == TOOL_NAME:
            return json.dumps(block.input, ensure_ascii=False), usage_from_response(response)
    raise ValueError("Claude returned no structured tool result")
