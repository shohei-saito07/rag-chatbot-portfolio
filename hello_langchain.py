from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import OllamaLLM

from settings import settings

# LLMの設定
llm = OllamaLLM(
    model=settings.ollama_model,
    base_url=settings.ollama_base_url,
)

# プロンプトテンプレートの作成
prompt = ChatPromptTemplate.from_template(
    "あなたは{role}です。質問：{question}"
)

# ChainをつなぐPipeで
chain = prompt | llm

# 実行
response = chain.invoke({
    "role":"料理の専門家",
    "question": "カレーの作り方を教えてください"
})
print(response)
