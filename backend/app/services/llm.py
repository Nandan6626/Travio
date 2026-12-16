import logging
import time
from typing import Any, Protocol, TypeVar
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
import openai
from pydantic import BaseModel

from app.core.config import Settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# Models whose API rejects reasoning_effort are remembered per process after first 400.
_UNSUPPORTED_REASONING_MODELS: set[str] = set()


class LlmError(Exception):
    """Typed LLM failure mapped to user-friendly PlannerError codes."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


class LlmClientProtocol(Protocol):
    total_input_tokens: int
    total_output_tokens: int
    call_count: int

    async def structured(
        self,
        system: str,
        user: str,
        schema: type[T],
        *,
        purpose: str,
    ) -> T: ...


def _extract_tokens(raw_message: Any) -> tuple[int, int]:
    usage = getattr(raw_message, "usage_metadata", None)
    if isinstance(usage, dict):
        in_tok = int(usage.get("input_tokens") or 0)
        out_tok = int(usage.get("output_tokens") or 0)
        return in_tok, out_tok

    resp_meta = getattr(raw_message, "response_metadata", None)
    if isinstance(resp_meta, dict):
        token_usage = resp_meta.get("token_usage") or resp_meta.get("usage")
        if isinstance(token_usage, dict):
            in_tok = int(token_usage.get("prompt_tokens") or token_usage.get("input_tokens") or 0)
            out_tok = int(token_usage.get("completion_tokens") or token_usage.get("output_tokens") or 0)
            return in_tok, out_tok

    return 0, 0


def _is_reasoning_unsupported_error(exc: openai.BadRequestError) -> bool:
    text = str(exc).lower()
    return "reasoning" in text and ("unsupported" in text or "unknown" in text or "not supported" in text)


class LlmClient:
    """Thin wrapper around ChatOpenAI structured outputs with call and token limits."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.model_name = settings.openai_model
        self.max_calls = max(1, settings.ai_max_llm_calls_per_plan)
        self.call_count = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0

    def _build_chat_model(self, *, use_reasoning: bool) -> ChatOpenAI:
        kwargs: dict[str, Any] = {
            "model": self.model_name,
            "api_key": self.settings.openai_api_key,
            "timeout": self.settings.openai_timeout_seconds,
            "max_retries": 2,
            "max_tokens": self.settings.openai_max_output_tokens,
        }
        effort = self.settings.openai_reasoning_effort.strip()
        if use_reasoning and effort and self.model_name not in _UNSUPPORTED_REASONING_MODELS:
            kwargs["reasoning_effort"] = effort
        return ChatOpenAI(**kwargs)

    async def structured(
        self,
        system: str,
        user: str,
        schema: type[T],
        *,
        purpose: str,
    ) -> T:
        """Invoke the LLM and return a validated Pydantic instance of `schema`."""
        if self.call_count >= self.max_calls:
            raise LlmError("too_many_calls", "LLM call limit reached for plan.")

        self.call_count += 1
        use_reasoning = bool(
            self.settings.openai_reasoning_effort.strip()
            and self.model_name not in _UNSUPPORTED_REASONING_MODELS
        )
        messages = [SystemMessage(content=system), HumanMessage(content=user)]
        started = time.monotonic()

        for attempt in range(2):
            chat_model = self._build_chat_model(use_reasoning=use_reasoning)
            runnable = chat_model.with_structured_output(
                schema,
                method="json_schema",
                strict=True,
                include_raw=True,
            )
            try:
                result = await runnable.ainvoke(messages)
                break
            except openai.BadRequestError as exc:
                if attempt == 0 and use_reasoning and _is_reasoning_unsupported_error(exc):
                    logger.warning(
                        "Model %s rejected reasoning_effort; disabling for this model",
                        self.model_name,
                    )
                    _UNSUPPORTED_REASONING_MODELS.add(self.model_name)
                    use_reasoning = False
                    continue
                logger.warning("OpenAI BadRequestError purpose=%s model=%s", purpose, self.model_name)
                raise LlmError("bad_output", "OpenAI rejected the structured request.") from exc
            except (openai.AuthenticationError, openai.PermissionDeniedError) as exc:
                logger.error("OpenAI authentication/permission error purpose=%s", purpose)
                raise LlmError("auth", "OpenAI authentication failed.") from exc
            except openai.RateLimitError as exc:
                logger.warning("OpenAI rate limit/quota error purpose=%s", purpose)
                raise LlmError("rate_limited", "OpenAI rate limit reached.") from exc
            except (openai.APITimeoutError, TimeoutError) as exc:
                logger.warning("OpenAI timeout purpose=%s", purpose)
                raise LlmError("timeout", "OpenAI request timed out.") from exc
            except openai.APIStatusError as exc:
                status_code = getattr(exc, "status_code", 500)
                if status_code in (401, 403):
                    raise LlmError("auth", "OpenAI authentication failed.") from exc
                if status_code == 429 or status_code >= 500:
                    raise LlmError("rate_limited", "OpenAI service unavailable.") from exc
                raise LlmError("bad_output", "OpenAI returned an error.") from exc
            except openai.APIConnectionError as exc:
                logger.warning("OpenAI connection error purpose=%s", purpose)
                raise LlmError("rate_limited", "Could not connect to OpenAI.") from exc
            except Exception as exc:
                logger.warning(
                    "Unexpected LLM error purpose=%s err=%s",
                    purpose,
                    type(exc).__name__,
                )
                raise LlmError("bad_output", "Structured output invocation failed.") from exc

        duration_ms = int((time.monotonic() - started) * 1000)
        if not isinstance(result, dict):
            raise LlmError("bad_output", "Expected dict from include_raw=True")

        raw_msg = result.get("raw")
        in_tok, out_tok = _extract_tokens(raw_msg)
        self.total_input_tokens += in_tok
        self.total_output_tokens += out_tok

        logger.info(
            "LLM call purpose=%s model=%s input_tokens=%d output_tokens=%d duration_ms=%d",
            purpose,
            self.model_name,
            in_tok,
            out_tok,
            duration_ms,
        )

        parsing_error = result.get("parsing_error")
        parsed = result.get("parsed")
        if parsing_error is not None or parsed is None or not isinstance(parsed, schema):
            logger.warning(
                "LLM output parse failed purpose=%s err=%s",
                purpose,
                type(parsing_error).__name__ if parsing_error else "NoneParsed",
            )
            raise LlmError("bad_output", "Model output did not match required schema.")

        return parsed
