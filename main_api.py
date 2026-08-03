from fastapi import FastAPI
from pydantic import BaseModel

from services.rag_service import create_rag_chain

# ===========================================
# Pydanticでリクエスト・レスポンスの型を定義
# ===========================================

# リクエストの型（クライアントから送られてくる質問）
class AskRequest(BaseModel):
    question: str  # 質問は必ず文字列

class SourceItem(BaseModel):
    title: str  # 出典文書名
    excerpt: str  # 検索にヒットした本文抜粋
    page_number: int | None = None  # PDF由来の場合のページ番号

# レスポンスの型（APIが返す回答）
class AskResponse(BaseModel):
    question: str  # 質問
    answer:   str  # 回答
    sources: list[SourceItem]  # 出典

# ===========================================
# FastAPIアプリの作成
# ===========================================

app = FastAPI(
    title = "社内ドキュメント検索AI",
    description = "LangChain * ChromaDBを使ったRAG API",
    version="1.0.0"
)

# ===========================================
# 起動時にChromaDB・Chainを初期化
# ===========================================

# Chainの作成
chain = create_rag_chain()

# ===========================================
# エンドポイント
# ===========================================

# ルートエンドポイント
@app.get("/")
def read_root():
    return {"message": "RAG API is running!"}

# POSTメソッドに変更 + Pydantic対応
@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest):
    # request.question で質問を取り出す
    result = chain.invoke(request.question)
    return AskResponse(
        question = request.question,
        answer=result["answer"],
        sources=result["sources"],
    )
