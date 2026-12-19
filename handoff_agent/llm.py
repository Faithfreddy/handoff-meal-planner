"""Model calls against an OpenAI-compatible endpoint.

Defaults to a local llama.cpp server running an open-weight model.
Point LLM_BASE_URL / LLM_API_KEY / LLM_MODEL at any OpenAI-compatible
provider to swap models. Every call is wrapped in a gen_ai.chat span
carrying the provider's real usage numbers.
"""
import json
import os
import time

import sentry_sdk
from openai import OpenAI

from .tracing import CURRENT_CONVERSATION, parts

BASE_URL = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:8080/v1")
API_KEY = os.environ.get("LLM_API_KEY", "local-no-key")
MODEL = os.environ.get("LLM_MODEL", "qwen2.5-1.5b-instruct")
PROVIDER = os.environ.get("LLM_PROVIDER", "llama.cpp (local, open-weight)")

_client = None


def client():
    global _client
    if _client is None:
        _client = OpenAI(base_url=BASE_URL, api_key=API_KEY, timeout=300)
    return _client


class ChatResult:
    def __init__(self, text, input_tokens, output_tokens, latency_s, finish_reason):
        self.text = text
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.latency_s = latency_s
        self.finish_reason = finish_reason


def chat(agent_name, system, user, max_tokens=300, temperature=0.2):
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    with sentry_sdk.start_span(
        name=f"chat {MODEL}",
        attributes={
            "sentry.op": "gen_ai.chat",
            "gen_ai.operation.name": "chat",
            "gen_ai.provider.name": PROVIDER,
            "gen_ai.request.model": MODEL,
            "gen_ai.agent.name": agent_name,
            "gen_ai.conversation.id": CURRENT_CONVERSATION.get(),
            "gen_ai.system_instructions": system,
            "gen_ai.input.messages": parts(messages),
            "gen_ai.request.temperature": temperature,
            "gen_ai.request.max_tokens": max_tokens,
        },
    ) as span:
        start = time.time()
        resp = client().chat.completions.create(
            model=MODEL,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        latency = time.time() - start
        text = resp.choices[0].message.content or ""
        usage = resp.usage
        span.set_attributes(
            {
                "gen_ai.response.model": resp.model,
                "gen_ai.response.id": resp.id,
                "gen_ai.response.finish_reasons": json.dumps(
                    [resp.choices[0].finish_reason]
                ),
                "gen_ai.usage.input_tokens": usage.prompt_tokens,
                "gen_ai.usage.output_tokens": usage.completion_tokens,
                "gen_ai.usage.total_tokens": usage.total_tokens,
                "gen_ai.output.messages": parts(
                    [{"role": "assistant", "content": text}]
                ),
            }
        )
        return ChatResult(
            text=text.strip(),
            input_tokens=usage.prompt_tokens,
            output_tokens=usage.completion_tokens,
            latency_s=latency,
            finish_reason=resp.choices[0].finish_reason,
        )
