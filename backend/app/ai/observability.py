from typing import Any

from sqlalchemy.orm import Session

from app.ai.base import ProviderMeta
from app.core.config import get_settings
from app.core.logging import logger
from app.models.ai_ops import AITrace

_langfuse_client: Any = None
_langfuse_initialized = False


def get_langfuse_client():
    """Lazily initialize Langfuse client only when credentials are configured."""
    global _langfuse_client, _langfuse_initialized
    if _langfuse_initialized:
        return _langfuse_client
    _langfuse_initialized = True
    settings = get_settings()
    if not settings.langfuse_enabled:
        return None
    try:
        from langfuse import get_client  # type: ignore[import-not-found]

        _langfuse_client = get_client()
        logger.info("Langfuse observability enabled")
    except Exception as exc:  # pragma: no cover - optional dependency
        logger.warning("Langfuse configured but unavailable: %s", type(exc).__name__)
        _langfuse_client = None
    return _langfuse_client


def record_ai_trace(
    db: Session,
    *,
    workspace_id: str,
    operation: str,
    meta: ProviderMeta,
    status: str = "success",
    job_id: str | None = None,
    input_ref: str | None = None,
    output_ref: str | None = None,
    error_type: str | None = None,
) -> AITrace:
    """Persist structured AI execution metadata to DB and optionally emit to Langfuse."""
    langfuse_trace_id: str | None = None
    lf = get_langfuse_client()
    if lf is not None:
        try:  # pragma: no cover - external optional service
            with lf.start_as_current_observation(
                as_type="generation",
                name=f"productsignal.{operation}",
                model=meta.model_name,
                input={"input_ref": input_ref, "workspace_id": workspace_id},
            ) as obs:
                obs.update(
                    output={"output_ref": output_ref, "status": status},
                    usage_details={
                        "input_tokens": meta.input_tokens or 0,
                        "output_tokens": meta.output_tokens or 0,
                    },
                    metadata={"prompt_version": meta.prompt_version, "is_demo": meta.is_demo},
                )
                langfuse_trace_id = getattr(obs, "trace_id", None)
        except Exception as exc:
            logger.warning("Failed to export trace to Langfuse: %s", type(exc).__name__)

    trace = AITrace(
        workspace_id=workspace_id,
        job_id=job_id,
        operation=operation,
        provider=meta.provider,
        model_name=meta.model_name,
        prompt_version=meta.prompt_version,
        input_ref=input_ref,
        output_ref=output_ref,
        status=status,
        latency_ms=meta.latency_ms,
        input_tokens=meta.input_tokens,
        output_tokens=meta.output_tokens,
        estimated_cost_usd=meta.estimated_cost_usd,
        error_type=error_type,
        langfuse_trace_id=langfuse_trace_id,
    )
    db.add(trace)
    return trace
