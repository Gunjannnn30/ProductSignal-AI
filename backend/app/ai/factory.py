from urllib.parse import urlparse

from app.ai.base import BaseAIProvider
from app.ai.demo_provider import DemoAIProvider
from app.ai.openai_provider import OpenAICompatibleProvider
from app.core.config import Settings, get_settings
from app.core.exceptions import bad_request
from app.models.auth import Workspace

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "host.docker.internal", "ollama", "vllm"}


def _is_local_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        return parsed.scheme in ("http", "https") and host in LOCAL_HOSTS
    except ValueError:
        return False


def get_ai_provider(
    workspace: Workspace | None = None,
    settings: Settings | None = None,
) -> BaseAIProvider:
    cfg = settings or get_settings()
    chosen = (workspace.ai_provider_override if workspace else None) or cfg.ai_provider

    if chosen == "demo":
        return DemoAIProvider(prompt_version=cfg.prompt_version, embedding_dim=cfg.embedding_dim)

    if chosen == "openai":
        if workspace is not None and not workspace.allow_external_ai:
            raise bad_request(
                "External AI provider requires explicit authorization in Workspace Settings before sending customer feedback.",
                code="external_ai_not_authorized",
            )
        if not cfg.openai_api_key:
            raise bad_request(
                "OPENAI_API_KEY is not configured. Set AI_PROVIDER=demo for local deterministic mode or add your key in .env.",
                code="missing_api_key",
            )
        return OpenAICompatibleProvider(
            provider_name="openai",
            api_key=cfg.openai_api_key,
            model_name=cfg.openai_model,
            embedding_model_name=cfg.embedding_model,
            embedding_dimensions=cfg.embedding_dim,
            base_url=cfg.ai_base_url or None,
            prompt_version=cfg.prompt_version,
            max_retries=cfg.classification_max_retries,
            input_cost_per_1m=cfg.ai_input_cost_per_1m,
            output_cost_per_1m=cfg.ai_output_cost_per_1m,
            embedding_cost_per_1m=cfg.ai_embedding_cost_per_1m,
        )

    if chosen == "local":
        if not cfg.ai_base_url:
            raise bad_request(
                "AI_BASE_URL must be configured when AI_PROVIDER=local.",
                code="missing_base_url",
            )
        if not _is_local_url(cfg.ai_base_url) and (
            workspace is not None and not workspace.allow_external_ai
        ):
            raise bad_request(
                "Non-local AI_BASE_URL requires explicit external AI authorization in Workspace Settings.",
                code="external_ai_not_authorized",
            )
        return OpenAICompatibleProvider(
            provider_name="local",
            api_key=cfg.openai_api_key or "local-key",
            model_name=cfg.openai_model,
            embedding_model_name=cfg.embedding_model,
            embedding_dimensions=cfg.embedding_dim,
            base_url=cfg.ai_base_url,
            prompt_version=cfg.prompt_version,
            max_retries=cfg.classification_max_retries,
        )

    raise bad_request(f"Unsupported AI provider: {chosen}")
