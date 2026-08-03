# IT運用ナレッジ検索RAG

[![CI](https://github.com/shohei-saito07/rag-chatbot-portfolio/actions/workflows/ci.yml/badge.svg)](https://github.com/shohei-saito07/rag-chatbot-portfolio/actions/workflows/ci.yml)

IT運用手順や社内規定を検索し、根拠となる文書を使って回答するRAGアプリです。
現在はローカルのOllama、LangChain、ChromaDB、Streamlit、FastAPIで開発しています。

本リポジトリの文書、規定、数値、質問例は、すべてデモ用に作成した架空データです。実在する企業や組織とは関係ありません。

GitHubで公開できるポートフォリオとして、秘密情報や非公開文書を含めずに管理しています。

## 目的

- IT運用ドキュメントに対して自然言語で質問できるようにする。
- 検索した文書を根拠に、回答を生成する。
- PDF取込、出典表示、根拠不足時の回答抑制まで段階的に対応する。
- ポートフォリオとして「業務で使えるRAGアプリ」を見せられる状態にする。

## 開発環境

- Python 3.11.9
- uv
- Ollama
- LangChain / ChromaDB
- Streamlit / FastAPI
- Docker / Docker Compose

## 主な構成

```text
rag-chatbot-portfolio/
├── .env.example           # 公開可能な環境変数の設定例
├── .github/workflows/     # push・PR時に動くCI
├── README.md              # 人間・GitHub向けの説明
├── DEVELOPMENT_LOG.md     # 開発経緯と次回作業メモ
├── AGENTS.md              # Codex向けの作業ルール
├── CLAUDE.md              # Claude向けの作業ルール
├── main_api.py            # FastAPI版の入口
├── rag_app.py             # Streamlit版の入口
├── docs/                  # 取込み対象PDFの置き場所（PDFはGit管理しない）
├── evals/                 # RAG評価用の質問ケース
├── services/
│   └── rag_service.py     # RAG処理の共通サービス
├── scripts/
│   ├── check_env.py       # 環境診断
│   ├── compare_embeddings.py # Embeddingモデル比較CLI
│   ├── evaluate_rag.py    # RAG評価CLI
│   └── ingest_pdf.py      # PDF取込CLI
├── tests/
│   ├── test_environment.py
│   └── test_rag_service.py
├── Makefile               # よく使うコマンドの入口
├── pyproject.toml
├── uv.lock                # 依存関係のバージョン固定
├── Dockerfile
└── docker-compose.yml
```

## 現在できること

- サンプル文書をChromaDBへ登録する。
- ChromaDBに登録した文書を検索する。
- Ollamaを使って回答を生成する。
- Streamlitのチャット画面から質問する。
- FastAPIの `POST /ask` から質問する。
- FastAPIの回答に出典文書名、ページ番号、本文抜粋を含める。
- Streamlit画面に出典文書名とページ番号をバッジ表示する。
- RAG処理を `services/rag_service.py` に共通化している。
- サンプル文書の固定IDにより、ChromaDBへの重複登録を防いでいる。
- `docs/` 配下のPDFをチャンク分割してChromaDBへ手動登録できる。
- 検索結果の関連度が低い場合は、根拠不足として回答を抑制する。
- 評価用の質問ケースを使って、回答可否と出典の妥当性を確認できる。
- メモリ内DBを使い、既存DBを変更せずにEmbeddingモデルの検索結果を比較できる。

## 最近直したこと

以前は、関係ない質問でもChromaDBが近い文書を3件返し、LLMがそれらしい回答を生成する可能性がありました。

```text
質問: 社員食堂のカレーはいくらですか？
以前: 関係ない社内規定を出典にして回答する可能性がある
現在: 資料内に十分な根拠が見つかりませんでした。
```

現在は、検索結果に関連度のしきい値を設定しています。
しきい値を満たす文書がない場合は、LLMに回答させず、根拠不足メッセージと空の出典リストを返します。

また、以前はアプリを起動するたびに同じサンプル文書がChromaDBへ追加されていました。

```text
本来: 6件
以前: 6件 -> 12件 -> 18件 -> 24件 ...
現在: 6件 -> 6件 -> 6件
```

現在は、各サンプル文書に固定IDを付けています。
登録前に「同じIDの文書が既にあるか」を確認し、未登録の文書だけ追加します。

## 初回セットアップ

### 1. Python依存関係

```bash
uv sync
cp .env.example .env
```

`uv sync` は `.python-version` を参照し、Python 3.11の仮想環境を `.venv` へ作成します。

### 2. Ollama

Ollamaを起動し、使用するモデルを準備します。

```bash
ollama serve
ollama pull llama3.2
ollama pull nomic-embed-text
```

Ollamaアプリを使用している場合は、アプリから起動しても構いません。

### 3. 環境診断

```bash
make check
```

Ollamaを起動する前にPython環境だけ確認する場合:

```bash
make check-python
```

## 起動

Streamlit:

```bash
make app
```

FastAPI:

```bash
make api
```

FastAPI起動後は、次のURLでAPI仕様を確認できます。

```text
http://127.0.0.1:8000/docs
```

## PDF取込

取込みたいPDFは `docs/` 配下に置きます。
PDFには社内情報が含まれる可能性があるため、`docs/` 配下のPDFはGit管理しません。

1ファイルだけ取り込む場合:

```bash
uv run python -m scripts.ingest_pdf docs/manual.pdf
```

`docs/` 配下のPDFをまとめて取り込む場合:

```bash
make ingest
```

PDFは500文字前後のチャンクへ分割し、`pdf-{ファイル名}-p{ページ番号}-c{チャンク番号}` の固定IDで登録します。
同じPDFを再度取り込んでも、登録済みのチャンクはスキップします。

## API例

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"リモートワークは週何日までですか？"}'
```

回答例:

```json
{
  "question": "リモートワークは週何日までですか？",
  "answer": "リモートワークは週3日まで申請可能です。",
  "sources": [
    {
      "title": "リモートワーク規定",
      "excerpt": "リモートワーク規定\nリモートワークは週3日まで申請可能です。...",
      "page_number": null
    }
  ]
}
```

根拠不足時の回答例:

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"社員食堂のカレーはいくらですか？"}'
```

```json
{
  "question": "社員食堂のカレーはいくらですか？",
  "answer": "資料内に十分な根拠が見つかりませんでした。",
  "sources": []
}
```

## テストと静的解析

```bash
make test
make lint
```

個別に実行する場合:

```bash
uv run pytest
uv run ruff check .
uv run python -m scripts.check_env --skip-ollama
```

## RAG評価

`evals/rag_cases.json` に、回答してほしい質問と回答を抑制してほしい質問を定義しています。
次のコマンドで、実際のRAGチェーンに質問し、出典や根拠不足時の挙動を確認できます。

```bash
make eval
```

出力例:

```text
[OK] remote_work_days: リモートワークは週何日までですか？
[OK] remote_work_days_paraphrase: 在宅勤務は週に何日までできますか？
[OK] overtime_over_45_hours: 残業45時間を超えた場合は？
[OK] cafeteria_curry_price: 社員食堂のカレーはいくらですか？
[OK] bonus_payment_month: 賞与は何月に支給されますか？
[OK] internal_wifi_password: 社内Wi-Fiのパスワードは何ですか？

6/6 passed
```

## Embeddingモデル比較

比較候補のモデルをOllamaへ追加します。

```bash
ollama pull qwen3-embedding:0.6b
```

`evals/embedding_cases.json` の7件を使い、モデルごとに検索1位の文書、関連度、検索時間、回答可否を分離できるスコア差を確認します。

```bash
uv run python -m scripts.compare_embeddings --model nomic-embed-text
uv run python -m scripts.compare_embeddings --model qwen3-embedding:0.6b
```

比較にはコサイン方式のメモリ内ChromaDBを使用します。処理終了時に比較用データはメモリから破棄されるため、通常のEmbeddingモデル設定と `./chroma_db` は変更されません。

## Docker

Docker内のAPIから、ホストOSで起動しているOllamaへ接続します。

```bash
make docker-build
make docker-api
```

## 環境変数

| 変数 | デフォルト | 用途 |
|---|---|---|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama API |
| `OLLAMA_MODEL` | `llama3.2` | 回答生成モデル |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | Embeddingモデル |
| `CHROMA_PERSIST_DIRECTORY` | `./chroma_db` | ChromaDB保存先 |

## ClaudeとCodexの使い分け

このプロジェクトでは、ClaudeとCodexを次のように使い分けます。

| ツール | 主な役割 |
|---|---|
| Codex | 実装、デバッグ、テスト、リファクタリング、ローカル検証 |
| Claude | 設計整理、README改善、記事案、ポートフォリオとしての見せ方 |

詳細なルールは次のファイルに書いています。

- `AGENTS.md`: Codex向け
- `CLAUDE.md`: Claude向け

## 今後の実装

優先順位は次の通りです。

1. 評価ケースの追加と精度改善
2. READMEと画面スクリーンショットの整備
3. Amazon Bedrock、S3、ECS Fargateを使ったAWS公開

## 公開前チェック

GitHubで public 公開する前に、次を確認します。

- `.env` が含まれていないこと
- `chroma_db/` が含まれていないこと
- `docs/` 配下のPDFが含まれていないこと
- `.venv/` が含まれていないこと
- 会社名、顧客名、社内案件情報が含まれていないこと
- READMEだけで目的、起動方法、現在の機能が分かること
