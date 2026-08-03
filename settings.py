"""アプリ共通の環境設定。"""

from dataclasses import dataclass
from os import getenv

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True, slots=True)
class Settings:
    """環境変数から読み込むRAGアプリ設定。"""

    ollama_base_url: str
    ollama_model: str
    ollama_embedding_model: str
    chroma_persist_directory: str


settings = Settings(
    ollama_base_url=getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/"),
    ollama_model=getenv("OLLAMA_MODEL", "llama3.2"),
    ollama_embedding_model=getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text"),
    chroma_persist_directory=getenv("CHROMA_PERSIST_DIRECTORY", "./chroma_db"),
)
