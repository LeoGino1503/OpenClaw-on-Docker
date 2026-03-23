import json
import os
import socket
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from typing import Optional

from dotenv import find_dotenv, load_dotenv
from openai import OpenAI
from openai import AuthenticationError as OpenAIAuthenticationError
from openai import OpenAIError

if __package__:
    from .tools import crypto_tool, weather_tool
else:
    from tools import crypto_tool, weather_tool

# Load OPENAI_API_KEY from nearest .env (project root)
load_dotenv(find_dotenv(usecwd=True), override=False)


def _parse_api_keys() -> list[str]:
    raw_many = os.getenv("OPENAI_API_KEYS", "").strip()
    raw_single = os.getenv("OPENAI_API_KEY", "").strip()

    keys: list[str] = []
    if raw_many:
        for token in raw_many.replace("\n", ",").split(","):
            key = token.strip().strip('"').strip("'")
            if key:
                keys.append(key)

    if raw_single:
        key = raw_single.strip().strip('"').strip("'")
        if key:
            keys.append(key)

    unique_keys: list[str] = []
    seen: set[str] = set()
    for key in keys:
        if key not in seen:
            seen.add(key)
            unique_keys.append(key)

    return unique_keys


# Default ollama: trung khop docker-compose va tranh loi quota OpenAI khi chua cau hinh.
# Muon dung OpenAI: dat LLM_PROVIDER=openai + OPENAI_API_KEY trong .env
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
# Model name: gpt-4o-mini for OpenAI; e.g. llama3.2, qwen2.5 for Ollama
LLM_MODEL = os.getenv("LLM_MODEL", "").strip()
# Ollama on CPU can be slow; seconds (float)
OLLAMA_HTTP_TIMEOUT = float(os.getenv("OLLAMA_HTTP_TIMEOUT", "180"))

if LLM_PROVIDER in ("ollama", "local"):
    _chat_model = LLM_MODEL or "llama3.2"
    # Ollama OpenAI-compatible API; dummy key is fine
    CLIENTS = [
        OpenAI(
            api_key="ollama",
            base_url=OLLAMA_BASE_URL,
            timeout=OLLAMA_HTTP_TIMEOUT,
        )
    ]
elif LLM_PROVIDER == "openai":
    API_KEYS = _parse_api_keys()
    if not API_KEYS:
        raise RuntimeError(
            "Set OPENAI_API_KEY or OPENAI_API_KEYS in .env, "
            "or set LLM_PROVIDER=ollama for local models."
        )
    if any(key.startswith("AIza") for key in API_KEYS):
        raise RuntimeError(
            "One or more keys look like Google keys (AIza...). Use OpenAI API keys."
        )
    _chat_model = LLM_MODEL or "gpt-4o-mini"
    CLIENTS = [OpenAI(api_key=key) for key in API_KEYS]
else:
    raise RuntimeError(
        f"Unknown LLM_PROVIDER={LLM_PROVIDER!r}. Use 'openai' or 'ollama'."
    )


class AgentError(Exception):
    pass


def get_public_llm_config() -> dict[str, Any]:
    """Safe snapshot for debugging (no API keys)."""
    in_docker = Path("/.dockerenv").exists()
    ollama = LLM_PROVIDER in ("ollama", "local")
    base = OLLAMA_BASE_URL if ollama else None
    hints: list[str] = []
    if ollama:
        if in_docker and base and "127.0.0.1" in base:
            hints.append(
                "Dang chay trong container nhung OLLAMA_BASE_URL tro ve 127.0.0.1 — sai. "
                "Can http://ollama:11434/v1 (docker compose da set; recreate container: "
                "docker compose up -d --force-recreate backend)."
            )
        if not in_docker and base and "ollama" in (base or ""):
            hints.append(
                "Chay uvicorn tren may nhung OLLAMA_BASE_URL dung hostname 'ollama' — "
                "thuong sai. Dung http://127.0.0.1:11434/v1 neu Ollama publish cong ra host."
            )
    return {
        "llm_provider": LLM_PROVIDER,
        "llm_model": _chat_model,
        "ollama_base_url": base,
        "ollama_http_timeout_s": OLLAMA_HTTP_TIMEOUT if ollama else None,
        "running_in_docker": in_docker,
        "hints": hints or None,
    }


def ollama_tcp_probe() -> dict[str, Any]:
    """TCP reachability to Ollama host:port from this process (no HTTP)."""
    if LLM_PROVIDER not in ("ollama", "local"):
        return {"skipped": True, "reason": "not ollama provider"}
    parsed = urlparse(OLLAMA_BASE_URL)
    host = parsed.hostname or "ollama"
    port = parsed.port or 11434
    try:
        with socket.create_connection((host, port), timeout=3):
            pass
        return {"ok": True, "host": host, "port": port}
    except OSError as exc:
        return {"ok": False, "host": host, "port": port, "error": str(exc)}


def _is_insufficient_quota(exc: BaseException) -> bool:
    text = str(exc).lower()
    return "insufficient_quota" in text or "exceeded your current quota" in text


def _is_connection_error(exc: BaseException) -> bool:
    text = str(exc).lower()
    return (
        "connection error" in text
        or "connecterror" in text
        or "connection refused" in text
        or "failed to connect" in text
        or "name or service not known" in text
        or "nodename nor servname" in text
        or "temporary failure in name resolution" in text
    )


def _chat_completion(messages: list[dict[str, str]], temperature: float) -> Any:
    last_error: Optional[Exception] = None
    auth_failed_count = 0

    for client in CLIENTS:
        try:
            return client.chat.completions.create(
                model=_chat_model,
                messages=messages,
                temperature=temperature,
            )
        except OpenAIAuthenticationError as exc:
            auth_failed_count += 1
            last_error = exc
            continue
        except OpenAIError as exc:
            last_error = exc
            if _is_insufficient_quota(exc):
                raise AgentError(
                    "OpenAI het quota / chua nap tien (insufficient_quota). "
                    "Vao https://platform.openai.com/account/billing de kiem tra. "
                    "Hoac chuyen sang Ollama mien phi local: trong .env dat "
                    "LLM_PROVIDER=ollama va cai Ollama + pull model."
                ) from exc
            continue

    if auth_failed_count == len(CLIENTS):
        raise AgentError(
            "Tat ca OpenAI API keys deu khong hop le. Kiem tra lai trong file .env."
        ) from last_error
    if last_error:
        if LLM_PROVIDER in ("ollama", "local") and _is_connection_error(last_error):
            raise AgentError(
                f"Khong ket noi duoc Ollama tai {OLLAMA_BASE_URL}. "
                "Neu backend chay tren may (uvicorn, khong Docker): trong .env dat "
                "OLLAMA_BASE_URL=http://127.0.0.1:11434/v1 (hostname 'ollama' chi dung trong mang Docker). "
                "Neu backend chay trong docker compose: OLLAMA_BASE_URL=http://ollama:11434/v1 . "
                "Kiem tra container: docker ps | grep ollama ; pull model: docker exec -it ollama ollama pull "
                f"{_chat_model}"
            ) from last_error
        raise AgentError(
            f"Khong goi duoc LLM bang danh sach key / endpoint: {last_error}"
        ) from last_error
    raise AgentError("Khong co LLM client kha dung.")


def call_tool(tool_name: str, input_text: str) -> Any:
    if tool_name == "weather":
        return weather_tool(input_text)
    if tool_name == "crypto":
        return crypto_tool()
    return "No tool found"


def _decide_tool(user_input: str) -> str:
    prompt = f"""
You are an AI agent router.
Choose ONE tool name only from this list:
- weather
- crypto
- none

Rules:
- weather: if user asks about weather/climate/temperature for a place.
- crypto: if user asks bitcoin/crypto price.
- none: all other cases.

User: {user_input}
"""

    response = _chat_completion(
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )

    decision = (response.choices[0].message.content or "").strip().lower()
    if "weather" in decision:
        return "weather"
    if "crypto" in decision or "bitcoin" in decision:
        return "crypto"
    return "none"


def run_agent(user_input: str) -> str:
    try:
        tool_name = _decide_tool(user_input)
        tool_result = ""

        if tool_name != "none":
            try:
                result = call_tool(tool_name, user_input)
                tool_result = json.dumps(result, ensure_ascii=True)
            except Exception as exc:  # noqa: BLE001
                tool_result = f"Tool error: {exc}"

        final_prompt = f"""
You are a helpful assistant.
User: {user_input}
Tool used: {tool_name}
Tool result: {tool_result}
Answer naturally in concise Vietnamese.
If tool result has error, explain briefly and continue helping.
"""

        final = _chat_completion(
            messages=[{"role": "user", "content": final_prompt}],
            temperature=0.4,
        )
        return final.choices[0].message.content or "Xin loi, minh chua tao duoc phan hoi."
    except AgentError:
        raise
    except OpenAIAuthenticationError as exc:
        raise AgentError(
            "OpenAI API key khong hop le. Vui long dung key OpenAI dung dinh dang."
        ) from exc
    except OpenAIError as exc:
        raise AgentError(f"Loi ket noi LLM: {exc}") from exc
