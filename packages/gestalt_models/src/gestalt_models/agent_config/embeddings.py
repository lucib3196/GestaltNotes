"""Gemini embedding model configuration and construction."""

from enum import StrEnum

from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from pydantic import BaseModel

from .common import NonBlank


class GeminiEmbeddingModel(StrEnum):
    GEMINI_EMBEDDING_001 = "gemini-embedding-001"


class GeminiEmbeddingConfig(BaseModel):
    model: GeminiEmbeddingModel = GeminiEmbeddingModel.GEMINI_EMBEDDING_001


def build_embeddings(
    config: GeminiEmbeddingConfig,
    *,
    api_key: NonBlank,
) -> Embeddings:
    return GoogleGenerativeAIEmbeddings(
        model=config.model.value,
        api_key=api_key,
    )
