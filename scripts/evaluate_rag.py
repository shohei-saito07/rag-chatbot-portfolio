"""RAGの回答と出典を評価データで確認するCLI。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from services.rag_service import INSUFFICIENT_CONTEXT_MESSAGE, create_rag_chain

EVAL_CASES_PATH = Path("evals/rag_cases.json")


def normalize_text(text: str) -> str:
    """空白の揺れを無視して比較するため、文字列から空白を取り除く。"""
    return "".join(text.split())


def load_cases(path: Path) -> list[dict[str, Any]]:
    """評価ケースJSONを読み込む。"""
    return json.loads(path.read_text(encoding="utf-8"))


def source_titles(result: dict[str, Any]) -> list[str]:
    """RAG結果から出典タイトルだけを取り出す。"""
    sources = result.get("sources", [])
    return [str(source.get("title", "")) for source in sources if isinstance(source, dict)]


def evaluate_case(chain: Any, case: dict[str, Any]) -> tuple[bool, list[str], dict[str, Any]]:
    """1件の評価ケースを実行し、合否と失敗理由を返す。"""
    result = chain.invoke(str(case["question"]))
    answer = str(result.get("answer", ""))
    titles = source_titles(result)
    errors: list[str] = []

    if case["should_answer"]:
        if answer == INSUFFICIENT_CONTEXT_MESSAGE:
            errors.append("回答すべき質問が根拠不足として扱われました。")
        if not titles:
            errors.append("回答すべき質問なのに出典がありません。")

        expected_source = case.get("expected_source")
        if expected_source and expected_source not in titles:
            errors.append(f"期待した出典がありません: {expected_source}")

        normalized_answer = normalize_text(answer)
        for keyword in case.get("expected_answer_keywords", []):
            if normalize_text(str(keyword)) not in normalized_answer:
                errors.append(f"期待したキーワードが回答にありません: {keyword}")
    else:
        if answer != INSUFFICIENT_CONTEXT_MESSAGE:
            errors.append("回答すべきでない質問に回答しています。")
        if titles:
            errors.append(f"回答すべきでない質問に出典があります: {', '.join(titles)}")

    return not errors, errors, result


def main() -> int:
    """評価ケースを実行し、全件成功なら0、失敗があれば1を返す。"""
    cases = load_cases(EVAL_CASES_PATH)
    chain = create_rag_chain()
    passed = 0

    for case in cases:
        ok, errors, result = evaluate_case(chain, case)
        marker = "OK" if ok else "NG"
        print(f"[{marker}] {case['id']}: {case['question']}")
        print(f"  answer: {result.get('answer')}")
        print(f"  sources: {', '.join(source_titles(result)) or '(none)'}")

        for error in errors:
            print(f"  reason: {error}")

        if ok:
            passed += 1

    total = len(cases)
    print(f"\n{passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
