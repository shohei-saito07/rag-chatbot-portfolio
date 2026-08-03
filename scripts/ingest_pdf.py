"""PDF文書をChromaDBへ取り込むCLI。"""

from __future__ import annotations

import argparse
from pathlib import Path

from services.rag_service import build_pdf_chunks, create_vectorstore, ensure_pdf_documents


def find_pdf_paths(target: Path) -> list[Path]:
    """指定されたファイルまたはディレクトリからPDFパスを取得する。"""
    if target.is_file():
        return [target] if target.suffix.lower() == ".pdf" else []

    if target.is_dir():
        return sorted(
            path
            for path in target.rglob("*")
            if path.is_file() and path.suffix.lower() == ".pdf"
        )

    return []


def parse_args() -> argparse.Namespace:
    """CLI引数を解析する。"""
    parser = argparse.ArgumentParser(description="PDF文書をChromaDBへ取り込みます。")
    parser.add_argument("target", help="PDFファイル、またはPDFを含むディレクトリ")
    return parser.parse_args()


def main() -> int:
    """PDF取込処理を実行する。"""
    args = parse_args()
    target = Path(args.target)
    pdf_paths = find_pdf_paths(target)

    if not pdf_paths:
        print(f"[ingest_pdf] PDFが見つかりません: {target}")
        return 0

    vectorstore = create_vectorstore()
    total_added = 0
    total_skipped = 0

    for pdf_path in pdf_paths:
        print(f"[ingest_pdf] {pdf_path} を処理中...")
        documents, ids = build_pdf_chunks(str(pdf_path))
        added_count = ensure_pdf_documents(vectorstore, documents, ids)
        skipped_count = len(ids) - added_count
        total_added += added_count
        total_skipped += skipped_count
        print(
            "[ingest_pdf] "
            f"{len(ids)} チャンク生成 -> {added_count} 件追加, "
            f"{skipped_count} 件スキップ（登録済み）"
        )

    print(f"[ingest_pdf] 完了: {total_added} 件追加, {total_skipped} 件スキップ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
