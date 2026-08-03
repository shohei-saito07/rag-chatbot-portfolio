"""RAGサービスの最小テスト。"""

from unittest.mock import patch

from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from services.rag_service import (
    INSUFFICIENT_CONTEXT_MESSAGE,
    SAMPLE_DOCUMENTS,
    build_pdf_chunks,
    create_rag_chain,
    ensure_pdf_documents,
    format_retrieved_documents,
    format_source_items,
    normalize_retrieval_query,
    sample_document_ids,
    sample_langchain_documents,
)


class FakePyPDFLoader:
    """テスト用のPDFローダー。"""

    def __init__(self, pdf_path: str) -> None:
        self.pdf_path = pdf_path

    def load(self) -> list[Document]:
        return [
            Document(
                page_content="PDF本文です。申請期限は2週間前です。",
                metadata={"page": 0},
            )
        ]


class FakeVectorstore:
    """ensure_pdf_documents() の冪等性を確認するための簡易Chroma代替。"""

    def __init__(self) -> None:
        self.ids: set[str] = set()

    def get(self, ids: list[str]) -> dict[str, list[str]]:
        return {"ids": [document_id for document_id in ids if document_id in self.ids]}

    def add_documents(self, documents: list[Document], ids: list[str]) -> None:
        self.ids.update(ids)


def test_sample_document_ids_are_unique() -> None:
    """固定IDが重複していないことを確認する。"""
    ids = sample_document_ids()

    assert len(ids) == len(set(ids))
    assert len(ids) == len(SAMPLE_DOCUMENTS)


def test_sample_langchain_documents_have_source_metadata() -> None:
    """検索結果の出典表示に必要なmetadataが入っていることを確認する。"""
    documents = sample_langchain_documents()

    assert all(document.metadata["source"] for document in documents)
    assert all(document.metadata["document_id"] for document in documents)


def test_format_retrieved_documents_includes_source_title() -> None:
    """プロンプト用の文脈に出典名が含まれることを確認する。"""
    context = format_retrieved_documents(
        [
            Document(
                page_content="リモートワークは週3日までです。",
                metadata={"source": "リモートワーク規定"},
            )
        ]
    )

    assert "【リモートワーク規定】" in context
    assert "リモートワークは週3日までです。" in context


def test_format_source_items_returns_title_and_excerpt() -> None:
    """検索結果をAPI用の出典情報に変換できることを確認する。"""
    source_items = format_source_items(
        [
            Document(
                page_content="有給休暇は2週間前までに申請が必要です。",
                metadata={"source": "有給休暇申請ルール"},
            )
        ]
    )

    assert source_items == [
        {
            "title": "有給休暇申請ルール",
            "excerpt": "有給休暇は2週間前までに申請が必要です。",
            "page_number": None,
        }
    ]


def test_format_source_items_returns_none_for_missing_page_number() -> None:
    """ページ番号がないDocumentでも出典整形が壊れないことを確認する。"""
    source_items = format_source_items(
        [
            Document(
                page_content="リモートワークは週3日までです。",
                metadata={"source": "リモートワーク規定"},
            )
        ]
    )

    assert source_items[0]["page_number"] is None


def test_build_pdf_chunks_returns_documents_and_ids() -> None:
    """PDFチャンク生成関数がDocumentと固定IDを返すことを確認する。"""
    with patch("services.rag_service.PyPDFLoader", FakePyPDFLoader):
        documents, ids = build_pdf_chunks("docs/manual.pdf")

    assert documents
    assert ids
    assert len(documents) == len(ids)
    assert all(isinstance(document, Document) for document in documents)
    assert all(isinstance(document_id, str) for document_id in ids)


def test_build_pdf_chunks_metadata_has_required_fields() -> None:
    """PDFチャンクに出典表示と重複防止に必要なmetadataが入ることを確認する。"""
    with patch("services.rag_service.PyPDFLoader", FakePyPDFLoader):
        documents, _ = build_pdf_chunks("docs/manual.pdf")

    metadata = documents[0].metadata
    assert metadata["source"] == "manual"
    assert metadata["file_name"] == "manual.pdf"
    assert metadata["page_number"] == 1
    assert metadata["source_type"] == "pdf"
    assert metadata["document_id"]


def test_build_pdf_chunks_document_id_format() -> None:
    """PDFチャンクIDが既存サンプル文書と衝突しにくい形式であることを確認する。"""
    with patch("services.rag_service.PyPDFLoader", FakePyPDFLoader):
        _, ids = build_pdf_chunks("docs/manual.pdf")

    assert ids[0] == "pdf-manual-p1-c0"
    assert ids[0].startswith("pdf-")
    assert "-p" in ids[0]
    assert "-c" in ids[0]


def test_ensure_pdf_documents_is_idempotent() -> None:
    """同じPDFチャンクを2回取り込んでも2回目は追加されないことを確認する。"""
    vectorstore = FakeVectorstore()
    documents = [
        Document(
            page_content="PDF本文です。",
            metadata={"source": "manual", "document_id": "pdf-manual-p1-c0"},
        )
    ]
    ids = ["pdf-manual-p1-c0"]

    assert ensure_pdf_documents(vectorstore, documents, ids) == 1
    assert ensure_pdf_documents(vectorstore, documents, ids) == 0


def test_format_source_items_supports_pdf_documents() -> None:
    """PDF由来Documentも既存の出典整形関数で扱えることを確認する。"""
    source_items = format_source_items(
        [
            Document(
                page_content="PDF本文です。申請期限は2週間前です。",
                metadata={
                    "source": "manual",
                    "file_name": "manual.pdf",
                    "page_number": 1,
                    "source_type": "pdf",
                },
            )
        ]
    )

    assert source_items == [
        {
            "title": "manual",
            "excerpt": "PDF本文です。申請期限は2週間前です。",
            "page_number": 1,
        }
    ]


def test_normalize_retrieval_query_replaces_remote_work_alias() -> None:
    """在宅勤務という言い換えを、検索時だけ文書側の用語へ揃える。"""
    assert (
        normalize_retrieval_query("在宅勤務は週に何日までできますか？")
        == "リモートワークは週に何日までできますか？"
    )


def test_create_rag_chain_returns_answer_and_sources() -> None:
    """RAGチェーンの戻り値が回答と出典を含むdictであることを確認する。"""
    documents = [
        Document(
            page_content="リモートワークは週3日まで申請可能です。",
            metadata={"source": "リモートワーク規定"},
        )
    ]
    retriever = RunnableLambda(lambda _: documents)
    answer_chain = RunnableLambda(lambda _: "リモートワークは週3日まで申請可能です。")

    chain = create_rag_chain(retriever=retriever, answer_chain=answer_chain)
    result = chain.invoke("リモートワークは週何日までですか？")

    assert isinstance(result, dict)
    assert result["answer"] == "リモートワークは週3日まで申請可能です。"
    assert isinstance(result["sources"], list)
    assert result["sources"]
    assert result["sources"][0]["title"] == "リモートワーク規定"
    assert "リモートワークは週3日まで" in result["sources"][0]["excerpt"]
    assert result["sources"][0]["page_number"] is None


def test_create_rag_chain_returns_insufficient_context_when_no_documents() -> None:
    """検索結果がない場合はLLMに回答させず、根拠不足として返す。"""
    retriever = RunnableLambda(lambda _: [])
    answer_chain = RunnableLambda(lambda _: "この回答は使われない")

    chain = create_rag_chain(retriever=retriever, answer_chain=answer_chain)
    result = chain.invoke("社員食堂のカレーはいくらですか？")

    assert result == {
        "answer": INSUFFICIENT_CONTEXT_MESSAGE,
        "sources": [],
    }


def test_create_rag_chain_clears_sources_when_answer_has_insufficient_context() -> None:
    """文書取得後に根拠不足と判定した場合も、回答を抑制して出典を空にする。"""
    documents = [
        Document(
            page_content="公共Wi-Fiでの業務は禁止されています。",
            metadata={"source": "リモートワーク規定"},
        )
    ]
    retriever = RunnableLambda(lambda _: documents)
    answer_chain = RunnableLambda(lambda _: INSUFFICIENT_CONTEXT_MESSAGE)

    chain = create_rag_chain(retriever=retriever, answer_chain=answer_chain)
    result = chain.invoke("社内Wi-Fiのパスワードは何ですか？")

    assert result == {
        "answer": INSUFFICIENT_CONTEXT_MESSAGE,
        "sources": [],
    }
