"""RAGチェーンとサンプル文書の共通処理。"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from langchain_ollama import OllamaEmbeddings, OllamaLLM
from langchain_text_splitters import RecursiveCharacterTextSplitter

from settings import settings

COLLECTION_NAME = "it_ops_sample_documents"
PDF_CHUNK_SIZE = 500
PDF_CHUNK_OVERLAP = 50
RETRIEVAL_SCORE_THRESHOLD = 0.6
INSUFFICIENT_CONTEXT_MESSAGE = "資料内に十分な根拠が見つかりませんでした。"
RETRIEVAL_QUERY_ALIASES = {
    "在宅勤務": "リモートワーク",
}


@dataclass(frozen=True, slots=True)
class SampleDocument:
    """ローカル動作用のサンプル文書。"""

    id: str
    title: str
    content: str


SAMPLE_DOCUMENTS: tuple[SampleDocument, ...] = (
    SampleDocument(
        id="paid-leave-rule",
        title="有給休暇申請ルール",
        content="有給休暇は2週間前までに申請が必要です。申請は社内システムから行い、直属の上司の承認が必要です。繁忙期（3月・9月）は原則として有給取得を控えてください。",
    ),
    SampleDocument(
        id="overtime-rule",
        title="残業申請ルール",
        content="残業は事前申請が原則です。月45時間を超える場合は課長の承認に加え、人事部への報告が必要です。深夜残業（22時以降）は部長承認が必要です。",
    ),
    SampleDocument(
        id="expense-rule",
        title="経費精算ルール",
        content="経費精算は発生月の翌月10日までに提出してください。領収書は必須です。交通費は実費精算、接待費は1人あたり5,000円以内が原則です。",
    ),
    SampleDocument(
        id="remote-work-rule",
        title="リモートワーク規定",
        content="リモートワークは週3日まで申請可能です。コアタイムは10時〜15時です。公共Wi-Fiでの業務は禁止されています。",
    ),
    SampleDocument(
        id="incident-response-flow",
        title="システム障害対応フロー",
        content="本番障害発生時は障害管理票を起票してください。関係者にSlackで即時連絡し、30分以内に暫定対応策を報告します。復旧後24時間以内に原因報告書を提出します。",
    ),
    SampleDocument(
        id="security-policy",
        title="情報セキュリティポリシー",
        content="社外への情報持ち出しは原則禁止です。USBメモリの使用は情報システム部の承認が必要です。パスワードは90日ごとに変更してください。",
    ),
)


def sample_document_ids() -> list[str]:
    """サンプル文書の固定ID一覧を返す。"""
    return [document.id for document in SAMPLE_DOCUMENTS]


def sample_langchain_documents() -> list[Document]:
    """サンプル文書をLangChainのDocument形式へ変換する。"""
    return [
        Document(
            page_content=f"{document.title}\n{document.content}",
            metadata={"source": document.title, "document_id": document.id},
        )
        for document in SAMPLE_DOCUMENTS
    ]


def create_embeddings() -> OllamaEmbeddings:
    """OllamaのEmbeddingモデルを作成する。"""
    return OllamaEmbeddings(
        model=settings.ollama_embedding_model,
        base_url=settings.ollama_base_url,
    )


def create_vectorstore() -> Chroma:
    """ChromaDBを初期化し、未登録のサンプル文書だけを追加する。"""
    vectorstore = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=create_embeddings(),
        persist_directory=settings.chroma_persist_directory,
    )
    ensure_sample_documents(vectorstore)
    return vectorstore


def ensure_sample_documents(vectorstore: Chroma) -> None:
    """固定IDを使い、サンプル文書が重複登録されないようにする。"""
    ids = sample_document_ids()
    existing_ids = set(vectorstore.get(ids=ids).get("ids", []))
    documents = sample_langchain_documents()

    missing_documents = [
        document for document in documents if document.metadata["document_id"] not in existing_ids
    ]
    missing_ids = [
        document.metadata["document_id"]
        for document in documents
        if document.metadata["document_id"] not in existing_ids
    ]

    if missing_documents:
        vectorstore.add_documents(missing_documents, ids=missing_ids)


def pdf_document_id(stem: str, page_number: int, chunk_index: int) -> str:
    """PDFチャンク用の固定IDを生成する。"""
    return f"pdf-{stem}-p{page_number}-c{chunk_index}"


def build_pdf_chunks(pdf_path: str) -> tuple[list[Document], list[str]]:
    """PDFをページ単位で読み込み、ChromaDB登録用のチャンクと固定IDを返す。"""
    path = Path(pdf_path)
    pages = PyPDFLoader(str(path)).load()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=PDF_CHUNK_SIZE,
        chunk_overlap=PDF_CHUNK_OVERLAP,
    )

    documents: list[Document] = []
    ids: list[str] = []

    for page_index, page in enumerate(pages):
        raw_page_number = page.metadata.get("page", page_index)
        page_number = int(raw_page_number) + 1
        chunks = splitter.split_documents([page])

        for chunk_index, chunk in enumerate(chunks):
            document_id = pdf_document_id(path.stem, page_number, chunk_index)
            chunk.metadata = {
                **chunk.metadata,
                "source": path.stem,
                "file_name": path.name,
                "page_number": page_number,
                "source_type": "pdf",
                "document_id": document_id,
            }
            documents.append(chunk)
            ids.append(document_id)

    return documents, ids


def ensure_pdf_documents(vectorstore: Chroma, documents: list[Document], ids: list[str]) -> int:
    """固定IDを使い、PDFチャンクを重複なく追加する。追加件数を返す。"""
    if len(documents) != len(ids):
        msg = "documents と ids の件数が一致していません。"
        raise ValueError(msg)

    if not documents:
        return 0

    existing_ids = set(vectorstore.get(ids=ids).get("ids", []))
    missing = [
        (document, document_id)
        for document, document_id in zip(documents, ids, strict=True)
        if document_id not in existing_ids
    ]

    if missing:
        missing_documents, missing_ids = zip(*missing, strict=True)
        vectorstore.add_documents(list(missing_documents), ids=list(missing_ids))

    return len(missing)


def format_retrieved_documents(documents: Iterable[Document]) -> str:
    """検索結果をプロンプトへ渡しやすい文字列に整形する。"""
    formatted = []
    for document in documents:
        source = document.metadata.get("source", "出典不明")
        formatted.append(f"【{source}】\n{document.page_content}")
    return "\n\n".join(formatted)


def format_source_items(documents: Iterable[Document]) -> list[dict[str, str | int | None]]:
    """検索結果をAPIや画面へ返す出典情報に整形する。"""
    return [
        {
            "title": str(document.metadata.get("source", "出典不明")),
            "excerpt": document.page_content[:100],
            "page_number": document.metadata.get("page_number"),
        }
        for document in documents
    ]


def normalize_retrieval_query(question: str) -> str:
    """検索時だけ、質問内の言い換え表現を文書側の用語へ揃える。"""
    normalized = question
    for alias, canonical_term in RETRIEVAL_QUERY_ALIASES.items():
        normalized = normalized.replace(alias, canonical_term)
    return normalized


def create_rag_chain(*, retriever=None, answer_chain=None):
    """質問文字列を受け取り、RAG回答を返すLangChainチェーンを作成する。"""
    if retriever is None:
        vectorstore = create_vectorstore()
        retriever = vectorstore.as_retriever(
            search_type="similarity_score_threshold",
            search_kwargs={
                "k": 3,
                "score_threshold": RETRIEVAL_SCORE_THRESHOLD,
            },
        )

    if answer_chain is None:
        llm = OllamaLLM(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=0,
        )
        prompt = ChatPromptTemplate.from_template(
            f"""
あなたは社内規定に詳しいアシスタントです。
以下の文章だけを根拠に、質問へ日本語で回答してください。
回答に必要な条件、承認者、期限、数値は省略せず、文章の表現に沿って正確に答えてください。
文章に質問への答えが明記されていない場合は、推測や一般知識で補わず、
「{INSUFFICIENT_CONTEXT_MESSAGE}」だけを返してください。

文章:
{{context}}

質問:
{{question}}
"""
        )
        answer_chain = prompt | llm

    def answer_question(question: str) -> dict[str, object]:
        documents = retriever.invoke(normalize_retrieval_query(question))
        if not documents:
            return {
                "answer": INSUFFICIENT_CONTEXT_MESSAGE,
                "sources": [],
            }

        answer = str(
            answer_chain.invoke(
                {
                    "context": format_retrieved_documents(documents),
                    "question": question,
                }
            )
        ).strip()
        if answer == INSUFFICIENT_CONTEXT_MESSAGE:
            return {
                "answer": INSUFFICIENT_CONTEXT_MESSAGE,
                "sources": [],
            }

        return {
            "answer": answer,
            "sources": format_source_items(documents),
        }

    return RunnableLambda(answer_question)
