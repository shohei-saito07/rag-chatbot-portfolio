"""RAG開発に必要なローカル環境を診断する。"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from urllib.error import URLError
from urllib.request import urlopen

from settings import settings

REQUIRED_MODULES = {
    "chromadb": "ChromaDB",
    "fastapi": "FastAPI",
    "langchain_community": "LangChain Community",
    "langchain_core": "LangChain Core",
    "langchain_ollama": "LangChain Ollama",
    "pypdf": "pypdf",
    "streamlit": "Streamlit",
    "uvicorn": "Uvicorn",
}


def check_python() -> bool:
    """Python 3.11で動いていることを確認する。"""
    actual = sys.version_info[:2]
    ok = actual == (3, 11)
    marker = "OK" if ok else "NG"
    print(f"[{marker}] Python {sys.version.split()[0]} (required: 3.11.x)")
    return ok


def check_modules() -> bool:
    """必須モジュールがimport可能か確認する。"""
    missing = [
        display_name
        for module_name, display_name in REQUIRED_MODULES.items()
        if importlib.util.find_spec(module_name) is None
    ]
    if missing:
        print(f"[NG] Missing packages: {', '.join(missing)}")
        return False

    print("[OK] Required Python packages are installed")
    return True


def model_is_available(model_name: str, available_models: set[str]) -> bool:
    """タグ省略時も含めてOllamaモデルの存在を判定する。"""
    return model_name in available_models or f"{model_name}:latest" in available_models


def check_ollama() -> bool:
    """Ollama APIと必要モデルを確認する。"""
    endpoint = f"{settings.ollama_base_url}/api/tags"
    try:
        with urlopen(endpoint, timeout=3) as response:  # noqa: S310
            payload = json.load(response)
    except (OSError, URLError, json.JSONDecodeError) as exc:
        print(f"[NG] Ollama is unavailable at {settings.ollama_base_url}: {exc}")
        return False

    available_models = {
        model.get("name", "") for model in payload.get("models", []) if model.get("name")
    }
    required_models = {settings.ollama_model, settings.ollama_embedding_model}
    missing = sorted(
        model for model in required_models if not model_is_available(model, available_models)
    )
    if missing:
        print(f"[NG] Missing Ollama models: {', '.join(missing)}")
        return False

    print(f"[OK] Ollama is running with: {', '.join(sorted(required_models))}")
    return True


def main() -> int:
    """診断を実行し、不足があれば終了コード1を返す。"""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--skip-ollama",
        action="store_true",
        help="Python環境だけを確認する",
    )
    args = parser.parse_args()

    checks = [check_python(), check_modules()]
    if not args.skip_ollama:
        checks.append(check_ollama())

    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
