from functools import lru_cache
from typing import Awaitable, Callable

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from agent.config.context import ContextSchema
from agent.config.models import MODELS_BY_PROVIDER


@lru_cache(maxsize=1)
def get_model_cache() -> dict[str, BaseChatModel]:
    """Return initialized chat models keyed by model name."""
    return {
        model.value: init_chat_model(
            model_provider=model_provider.value,
            model=model.value,
            api_version="v1beta",
        )
        for model_provider, models in MODELS_BY_PROVIDER.items()
        for model in models
    }


def get_model(model_name: str) -> BaseChatModel:
    """Return a cached chat model by name."""
    try:
        return get_model_cache()[model_name]
    except KeyError as exc:
        available_models = ", ".join(sorted(get_model_cache()))
        raise ValueError(
            f"Unknown model {model_name!r}. Available models: {available_models}"
        ) from exc


class ModelRoutingMiddleware(AgentMiddleware):
    """Route model calls to the model selected in runtime context."""

    def wrap_model_call(  # type: ignore
        self,
        request: ModelRequest["ContextSchema"],
        handler: Callable[[ModelRequest["ContextSchema"]], ModelResponse],
    ) -> ModelResponse:
        """Route sync model calls through the cached model registry."""
        model_name = request.runtime.context.model

        return handler(request.override(model=get_model(model_name)))

    async def awrap_model_call(  # type: ignore
        self,
        request: ModelRequest["ContextSchema"],
        handler: Callable[[ModelRequest["ContextSchema"]], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        """Route async model calls through the cached model registry."""
        model_name = request.runtime.context.model
        return await handler(request.override(model=get_model(model_name)))
