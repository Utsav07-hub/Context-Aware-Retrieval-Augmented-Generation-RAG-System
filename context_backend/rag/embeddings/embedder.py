from threading import Lock

try:
    from langchain_huggingface import HuggingFaceEmbeddings
except ImportError:
    HuggingFaceEmbeddings = None


class EmbeddingModel:

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
    ):
        self.model = _get_embedding_model(model_name)

    def get_model(self):
        return self.model


_models = {}
_models_lock = Lock()


def _get_embedding_model(model_name: str):
    """Load one CPU model per name; serialize cold loads to prevent duplicates."""
    global HuggingFaceEmbeddings

    model = _models.get(model_name)
    if model is not None:
        return model

    with _models_lock:
        model = _models.get(model_name)
        if model is None:
            embeddings_class = HuggingFaceEmbeddings
            if embeddings_class is None:
                from langchain_huggingface import HuggingFaceEmbeddings as embeddings_class

            model = embeddings_class(
                model_name=model_name,
                model_kwargs={"device": "cpu"},
                encode_kwargs={"normalize_embeddings": True},
            )
            _models[model_name] = model
        return model


def _clear_embedding_model_cache():
    """Clear cached wrappers; intended for isolated tests and process shutdown."""
    with _models_lock:
        _models.clear()
