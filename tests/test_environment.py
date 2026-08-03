"""開発環境の最小スモークテスト。"""

import importlib.util
import sys

from settings import settings


def test_supported_python_version() -> None:
    assert sys.version_info[:2] == (3, 11)


def test_required_modules_are_available() -> None:
    modules = [
        "chromadb",
        "fastapi",
        "langchain_community",
        "langchain_core",
        "langchain_ollama",
        "pypdf",
        "streamlit",
        "uvicorn",
    ]
    assert all(importlib.util.find_spec(module) is not None for module in modules)


def test_default_settings_are_present() -> None:
    assert settings.ollama_base_url.startswith(("http://", "https://"))
    assert settings.ollama_model
    assert settings.ollama_embedding_model
    assert settings.chroma_persist_directory
