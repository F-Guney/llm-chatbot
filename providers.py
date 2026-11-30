"""
Providers module for managing API keys and configurations for different LLM providers.
"""

import os
import time

from typing import Iterator, Generator, Literal
from dataclasses import dataclass
from functools import cache
from dotenv import load_dotenv

lazy from openai import OpenAI
lazy from anthropic import Anthropic
lazy from google.genai import Client, types

load_dotenv()

# Mini model mapping for different providers
MINI_MODEL = {
    "openai": "gpt-4o-mini",
    "claude": "claude-haiku-5-5",
    "gemini": "gemini-3.5-flash-lite",
    "openrouter": "meta-llama/llama-3.3-70b-instruct",
}

# Env variable names for API keys for different providers
API_KEY_ENV = {
    "openai": "OPENAI_API_KEY",
    "claude": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
}

type Messages = list[dict[str, str]]

type TextStream = Generator[str, None, "Answer"]


@dataclass(slots=True)
class Answer:
    """
    prompt_tokens: The number of tokens used in the prompt.
    completion_tokens: The number of tokens used in the completion.
    cached_tokens: Input tokens read from the prompt cache (cheap).
    cache_write_tokens: Input tokens written to the cache.

    seconds: The time taken to generate the response in seconds.
    ttft: Time to first token in seconds (only set for streamed responses).
    """

    prompt_tokens: int
    completion_tokens: int
    cached_tokens: int = 0
    cache_write_tokens: int = 0
    cost: float | None = None
    seconds: float | None = None
    ttft: float | None = None


class StreamedAnswer:
    """
    Iterate over it to get text chunks;
    after iteration `.answer` holds the full Answer
    """

    def __init__(self, gen: TextStream) -> None:
        self._gen = gen
        self.answer: Answer | None = None

    def __iter__(self) -> Iterator[str]:
        start = time.perf_counter()
        ttft = None

        while True:
            try:
                chunk = next(self._gen)
            except StopIteration as done:
                self.answer = done.value
                break

            if ttft is None:
                ttft = time.perf_counter() - start

            yield chunk

        self.answer.seconds = time.perf_counter() - start
        self.answer.ttft = ttft


def get_api_key(env_var: str) -> str:
    """
    Retrieve the API key for the specified provider from environment variables.

    Args:
        env_var (str): The name of the API key to retrieve.

    Returns:
        str: The API key for the specified name.
    """
    value = os.getenv(env_var)

    if not value:
        raise RuntimeError(f"Environment variable '{env_var}' is not set.")

    return value


def count(obj: object, field: str) -> int:
    """Read the number of tokens used for a specific field from the provider's response."""
    return getattr(obj, field, None) or 0


@cache
def client(provider: str) -> OpenAI | Anthropic | Client:
    """Create client from the given provider"""
    if provider not in API_KEY_ENV:
        raise ValueError(f"Unsupported provider: {provider}")

    api_key = get_api_key(API_KEY_ENV[provider])

    match provider:
        case "openai":
            return OpenAI(api_key=api_key)
        case "claude":
            return Anthropic(api_key=api_key)
        case "gemini":
            return Client(api_key=api_key)
        case "openrouter":
            return OpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=api_key,
            )


def stream_openai(
    provider: Literal["openai", "openrouter"],
    model: str,
    system: str,
    messages: Messages,
    max_token: int,
    temperature: float,
) -> TextStream:
    """
    Stream a completion from OpenAI / OpenRouter.
    """
    stream = client(provider).chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}] + messages,
        max_completion_tokens=max_token,
        temperature=temperature,
        stream=True,
        stream_options={"include_usage": True},
    )

    usage = None

    for chunk in stream:
        if chunk.usage:
            usage = chunk.usage
        if chunk.choices and (delta := chunk.choices[0].delta.content):
            yield delta

    details = getattr(usage, "prompt_tokens_details", None)

    return Answer(
        count(usage, "prompt_tokens"),
        count(usage, "completion_tokens"),
        count(details, "cached_tokens"),
        count(details, "cache_write_tokens"),
        getattr(usage, "cost", None),
    )


def stream_claude(
    model: str,
    system: str,
    messages: Messages,
    max_token: int,
    temperature: float,
) -> TextStream:
    """
    Ask the Claude for a completion.
    """
    # Anthropic SDK 2.x removed temperature: current Claude models ignore sampling params.
    # Older models only: pass extra_body={"temperature": temperature}.
    with client("claude").messages.stream(
        model=model,
        system=system,
        messages=messages,
        max_tokens=max_token,
        cache_control={"type": "ephemeral"},
    ) as stream:
        yield from stream.text_stream
        final = stream.get_final_message()

    u = final.usage
    read = count(u, "cache_read_input_tokens")
    write = count(u, "cache_creation_input_tokens")

    return Answer(u.input_tokens + read + write, u.output_tokens, read, write)


def stream_gemini(
    model: str,
    system: str,
    messages: Messages,
    max_token: int,
    temperature: float,
) -> TextStream:
    """
    Ask the Gemini for a completion.
    """
    content = [
        {
            "role": "model" if m["role"] == "assistant" else "user",
            "parts": [{"text": m["content"]}],
        }
        for m in messages
    ]

    stream = client("gemini").models.generate_content_stream(
        model=model,
        contents=content,
        config=types.GenerateContentConfig(
            system_instruction=system,
            max_output_tokens=max_token,
            temperature=temperature,
        ),
    )

    usage = None

    for chunk in stream:
        if chunk.usage_metadata:
            usage = chunk.usage_metadata
        if text := chunk.text:
            yield text

    output = count(usage, "candidates_token_count") + count(
        usage, "thoughts_token_count"
    )

    return Answer(
        count(usage, "prompt_token_count"),
        output,
        count(usage, "cached_content_token_count"),
    )


def ask(
    provider: str,
    model: str,
    system: str,
    messages: Messages,
    max_token: int = 1000,
    temperature: float = 1.0,
) -> StreamedAnswer:
    match provider:
        case "openai" | "openrouter":
            gen = stream_openai(
                provider, model, system, messages, max_token, temperature
            )
        case "claude":
            gen = stream_claude(model, system, messages, max_token, temperature)
        case "gemini":
            gen = stream_gemini(model, system, messages, max_token, temperature)
        case _:
            raise ValueError(f"Unsupported provider: {provider}")

    return StreamedAnswer(gen)
