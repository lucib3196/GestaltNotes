from pydantic import BaseModel, Field, model_validator

from agent.config.models import MODELS_BY_PROVIDER, GeminiModel, ModelProvider


class ContextSchema(BaseModel):
    """Runtime context for graph-based dynamic model selection."""

    model_provider: ModelProvider = ModelProvider.GEMINI
    model: GeminiModel = Field(default=GeminiModel.GEMINI_3_5_FLASH)
    course_collection_name: str | None = None
    embedding_model: str | None = None
    course_name: str | None = None

    @model_validator(mode="after")
    def validate_model_matches_provider(self) -> "ContextSchema":
        """Validate that the configured model belongs to its provider."""
        valid_models = MODELS_BY_PROVIDER[self.model_provider]

        if self.model not in valid_models:
            raise ValueError(
                f"Model {self.model!r} is not valid for provider {self.model_provider!r}"
            )

        return self
