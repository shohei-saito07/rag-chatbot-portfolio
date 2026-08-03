"""一時的なChromaDBを使い、Embeddingモデルの検索結果を比較するCLI。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from time import perf_counter
from typing import Any

from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings

from services.rag_service import (
    SAMPLE_DOCUMENTS,
    normalize_retrieval_query,
    sample_document_ids,
    sample_langchain_documents,
)
from settings import settings

EMBEDDING_CASES_PATH = Path("evals/embedding_cases.json")
COMPARISON_COLLECTION_NAME = "embedding_model_comparison"


def parse_args() -> argparse.Namespace:
    """CLI引数を解析する。"""
    parser = argparse.ArgumentParser(description="Embeddingモデルの検索結果を測定します。")
    parser.add_argument(
        "--model",
        default=settings.ollama_embedding_model,
        help="測定するOllama Embeddingモデル",
    )
    return parser.parse_args()


def load_cases(path: Path) -> list[dict[str, Any]]:
    """比較用の質問をJSONから読み込む。"""
    return json.loads(path.read_text(encoding="utf-8"))


def source_title(document: Any) -> str:
    """検索された文書から出典タイトルを取得する。"""
    return str(document.metadata.get("source", "出典不明"))


def main() -> int:
    """指定されたEmbeddingモデルで7件の検索結果を測定する。"""
    args = parse_args()
    cases = load_cases(EMBEDDING_CASES_PATH)
    positive_scores: list[float] = []
    negative_scores: list[float] = []

    print(f"model: {args.model}")

    vectorstore = Chroma(
        collection_name=COMPARISON_COLLECTION_NAME,
        embedding_function=OllamaEmbeddings(
            model=args.model,
            base_url=settings.ollama_base_url,
        ),
        collection_configuration={"hnsw": {"space": "cosine"}},
    )
    vectorstore.add_documents(sample_langchain_documents(), ids=sample_document_ids())

    for case in cases:
        question = str(case["question"])
        retrieval_query = normalize_retrieval_query(question)
        started_at = perf_counter()
        results = vectorstore.similarity_search_with_relevance_scores(
            retrieval_query,
            k=len(SAMPLE_DOCUMENTS),
        )
        elapsed_ms = (perf_counter() - started_at) * 1000
        top_document, top_score = results[0]
        top_source = source_title(top_document)

        print(f"\n[{case['id']}] {question}")
        print(f"  top_source: {top_source}")
        print(f"  top_score: {top_score:.4f}")
        print(f"  search_time_ms: {elapsed_ms:.1f}")

        if case["should_answer"]:
            expected_source = str(case["expected_source"])
            expected_result = next(
                (
                    (rank, score)
                    for rank, (document, score) in enumerate(results, start=1)
                    if source_title(document) == expected_source
                ),
                None,
            )
            if expected_result is None:
                print(f"  expected_source: {expected_source} (not found)")
                continue

            expected_rank, expected_score = expected_result
            positive_scores.append(expected_score)
            print(f"  expected_source: {expected_source}")
            print(f"  expected_rank: {expected_rank}")
            print(f"  expected_score: {expected_score:.4f}")
        else:
            negative_scores.append(top_score)

    if positive_scores and negative_scores:
        lowest_positive = min(positive_scores)
        highest_negative = max(negative_scores)
        separation_gap = lowest_positive - highest_negative
        print("\nsummary:")
        print(f"  lowest_positive_score: {lowest_positive:.4f}")
        print(f"  highest_negative_score: {highest_negative:.4f}")
        print(f"  separation_gap: {separation_gap:.4f}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
