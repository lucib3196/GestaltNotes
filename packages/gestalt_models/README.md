# Gestalt Models

Shared Pydantic models and client builders used by the backend and agents.

```text
src/gestalt_models/
├── __init__.py                  # Existing convenience exports
├── agent_config/
│   ├── __init__.py              # Explicit configuration and builder exports
│   ├── agent_configuration.py   # Agent identity, prompt, optional vector-store config
│   ├── common.py                # Shared NonBlank field type
│   ├── embeddings.py            # Gemini model enum, config, embeddings builder
│   └── vectorstores.py          # Postgres/Astra configs and vector-store builder
├── structured_output/
│   ├── __init__.py              # Explicit generated-content model exports
│   ├── common.py                # Shared NonEmptyText field type
│   ├── flashcards.py            # Flashcard and FlashcardSet
│   ├── flow_diagram.py          # Diagram nodes, edges, validation, Mermaid rendering
│   └── multiple_choice.py       # Multiple-choice questions and question sets
└── retrieval/
    ├── __init__.py              # Retrieval metadata exports
    └── retrieval.py            # Indexed note-block document metadata
```

Prefer imports from the relevant subpackage:

```python
from gestalt_models.agent_config import (
    AgentConfiguration,
    GeminiEmbeddingConfig,
    PostgresConfig,
    build_embeddings,
    build_vector_store,
)
from gestalt_models.retrieval import NoteBlockDocumentMetadata
from gestalt_models.structured_output import Flashcard, FlowDiagram
```

`AgentConfiguration.vectorstore_config` accepts the discriminated
`PostgresConfig | AstraConfig` union defined in `agent_config/vectorstores.py`.
Pass this configuration and an embeddings client to `build_vector_store()`.
Embedding configuration remains separate; construct its client with
`build_embeddings(config, api_key=...)`. Applications load their own credentials
and pass them to these builders.

The package root retains its existing convenience exports. Its `VectorStoreConfig`
now refers to the provider-specific union, replacing the old generic model.
`NonBlank` is validated in Pydantic models; annotating a regular function argument
with it does not automatically validate that argument.
