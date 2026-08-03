# 開発ログ

このファイルは、Gitのコミット履歴だけでは分かりにくい「なぜそうしたか」「今どこまで進んだか」を残すための人間向けメモです。

## 2026/07/29

### 別PCの変更取込みと再確認

- GitHub側の2コミットを取り込み、ローカルと `origin/main` が `43b2b3d` で一致することを確認した。
- 根拠が文書に明記されていない場合は根拠不足メッセージだけを返し、出典を空にする変更を確認した。
- `uv run pytest` は17件成功、Ruffは成功、環境確認は3項目成功、RAG実評価は6/6だった。

### Embedding比較CLIのメモリ化

- Windowsでは、一時ChromaDBのファイルが使用中となり、終了時の削除で `PermissionError` が発生していた。
- 比較用のベクトルは実行後に保存する必要がないため、`TemporaryDirectory` と `persist_directory` を削除した。
- 比較用ChromaDBをメモリ上だけに作ることで、一時DBファイルの削除処理自体をなくした。
- 通常アプリの `./chroma_db`、Embeddingモデル、検索方法、比較結果は変更していない。
- nomicとqwenの両方で7件の比較が正常終了し、変更前と同じスコアになることを確認した。

```text
uv run ruff check scripts/compare_embeddings.py
                                      All checks passed!
nomic-embed-text                     分離差 -0.0737
qwen3-embedding:0.6b                 分離差 +0.2278
```

Macでは正常終了を確認済み。Windowsでは、この変更を取り込んだ後に終了エラーが解消するか最終確認する。

## 2026/07/25

### 作業再開時の整理

- 前回追加した有給休暇の評価ケースは、未解決の評価を安定版へ含めないため、`evals/rag_cases.json` から一時的に外した。
- 有給休暇ケースの質問、期待値、関連度、外した理由は、2026/07/24の記録に残している。
- 現在のRAG評価は、成功していた既存6ケースを対象とする状態へ戻った。
- 未コミット変更は、`langchain-chroma` への移行と開発ログの4ファイルになった。

```text
DEVELOPMENT_LOG.md
pyproject.toml
services/rag_service.py
uv.lock
```

### 移行後の再確認

`langchain-chroma` への移行後も、テスト、コード検査、環境設定、RAG評価がすべて成功した。

```text
uv run pytest                         16 passed
uv run ruff check .                  All checks passed!
uv run python -m scripts.check_env --skip-ollama
                                      2項目ともOK
make eval                            6/6 passed
```

この移行と開発記録は `e49e820 chore: migrate to langchain-chroma` としてコミットし、GitHubへプッシュした。

### Embeddingモデル比較

- 比較用の7件を `evals/embedding_cases.json` へ分離した。
- `scripts/compare_embeddings.py` を追加し、モデル名を `--model` で指定できるようにした。
- 比較時はコサイン方式の一時ChromaDBへ同じ6文書を登録し、既存の `./chroma_db` を変更しない。
- `qwen3-embedding:0.6b`（639 MB）をOllamaへ追加した。モデル本体はGit管理の対象外。
- 検索1位、期待する出典の順位とスコア、検索時間、回答可否を分離できるスコア差を表示する。
- 別チャットでも段階ごとに理解確認を行うように、`AGENTS.md` の学習ルールを具体化した。

最初はChromaの既定のユークリッド距離で測定したが、qwenの一部スコアがLangChainの想定する0〜1を下回り、警告が出た。
両モデルを同じ条件で比較するため、比較用DBだけコサイン方式を明示し、警告が出ない状態で再測定した。

```text
                           nomic-embed-text  qwen3-embedding:0.6b
回答すべき質問の最低値              0.6410                   0.6327
回答すべきでない質問の最高値        0.7148                   0.4049
分離差                              -0.0737                  +0.2278
```

7件の範囲では、nomicは回答可否を単一のしきい値で分離できなかった。
qwenは回答すべき4件が0.6327以上、回答すべきでない3件が0.4049以下となり、しきい値0.6で分離できた。
ただし、評価件数が少なくqwenの検索時間も長いため、通常アプリのEmbeddingモデルと既存DBはまだ変更しない。

```text
uv run pytest                         16 passed
uv run ruff check .                  All checks passed!
embedding_cases.json                 JSON構文正常
nomic-embed-text                     7件の測定完了
qwen3-embedding:0.6b                 7件の測定完了
```

次は、比較ケースを増やして再測定し、精度と速度を確認してからモデル変更を判断する。

## 2026/07/24

### 今日の到達点

- 有給休暇の申請期限を確認する評価ケースを `evals/rag_cases.json` へ追加した。
- `make eval` を実行し、既存6件は成功したが、有給休暇ケースは根拠不足となり、結果は6/7だった。
- 質問表現を変えた場合の関連度を測定し、しきい値だけでは安全に解決できないことを確認した。
- 今回はEmbeddingモデル、関連度しきい値、用語正規化を変更せず、後でEmbeddingモデル比較を行う方針にした。
- ChromaのLangChain連携を、非推奨のCommunity版から公式の `langchain-chroma` へ移行した。

### 有給休暇ケースの確認結果

追加した評価ケースは次の内容。

```text
質問: 有給休暇はいつまでに申請すればよいですか？
期待する出典: 有給休暇申請ルール
期待するキーワード: 2週間前
```

正しい文書は検索結果の1位だったが、関連度がしきい値0.6を下回ったため、検索結果から除外された。

```text
有給休暇はいつまでに申請すればよいですか？        0.4923
有給休暇の申請期限を教えてください。              0.5645
有給休暇は何週間前までに申請が必要ですか？        0.5827
```

一方、回答すべきでない質問には、より高い関連度になるものがある。

```text
社内Wi-Fiのパスワードは何ですか？                0.5966
```

有給休暇を通すためにしきい値を下げると、社内Wi-Fiの質問も通る可能性がある。
このため、現在の `nomic-embed-text` と評価データでは、単純なしきい値変更だけで両者を安全に分離できないと判断した。

### 現在の状態

- Embeddingモデル: `nomic-embed-text` のまま
- 関連度しきい値: `0.6` のまま
- 有給休暇専用の用語正規化: 追加しない
- RAG評価: 6/7
- 有給休暇の評価ケース: ローカルの未コミット変更として保持

### langchain-chromaへの移行

- `langchain-chroma==1.1.0` を依存関係へ追加した。
- `langchain_community.vectorstores.Chroma` を `langchain_chroma.Chroma` へ変更した。
- Chromaの初期化引数、コレクション名、保存先、検索条件は変更していない。
- 既存のChromaDBをそのまま読み込めることを確認した。
- RAG評価時のChroma非推奨警告が出なくなった。

```text
uv run pytest                         16 passed
uv run ruff check .                  success
uv run python -m scripts.check_env --skip-ollama
                                      success
make eval                            6/7（有給休暇のみ既知のNG）
```

### 次回の改善候補

1. `qwen3-embedding:0.6b` などの多言語Embeddingモデルで、同じ7件の関連度を測定する。
2. モデルごとに別のChromaDBを作り、既存DBを上書きせず比較する。
3. 回答すべき質問と回答すべきでない質問のスコアを分離できるか確認する。
4. 精度、速度、モデルサイズを比較してから、Embeddingモデルを変更するか判断する。

### 次回開始メモ

本日の変更はまだコミットしていない。作業ツリーには次の5ファイルの変更が残っている。

```text
DEVELOPMENT_LOG.md
evals/rag_cases.json
pyproject.toml
services/rag_service.py
uv.lock
```

`langchain-chroma` への移行は実装と確認まで完了している。

- `langchain-chroma==1.1.0` を追加済み。
- `from langchain_chroma import Chroma` へ変更済み。
- pytestの実際の出力は `16 passed`。
- Ruffの実際の出力は `All checks passed!`。
- `make eval` の実際の結果は `6/7 passed`。
- 以前出ていた `LangChainDeprecationWarning` は、移行後の評価出力には現れなかった。

RAG評価のNGは移行による不具合ではなく、新しく追加した有給休暇ケースの既知課題。
有給休暇ケースを含む変更を、評価が失敗する状態のまま `main` へコミットするかは未決定のため、次回は最初にコミット範囲を整理する。

次回は次の順番で再開する。

1. `git status` と `git diff` で本日の未コミット変更を確認する。
2. `langchain-chroma` 移行分と、有給休暇の未解決評価ケースをどの単位で記録するか決める。
3. 安定した `main` へ失敗中の評価を入れない方針なら、有給休暇ケースは開発ログに残してJSONから一時的に外す。
4. その後、Embeddingモデル比較を別作業として開始する。

## 2026/07/23

### 今日の到達点

- `scripts/evaluate_rag.py` の `load_cases()`、`source_titles()`、`evaluate_case()`、`main()` の役割と処理の流れを確認した。
- 残業45時間超の評価ケースに `課長` と `人事部` の必須キーワードを追加し、出典だけでなく回答内容も判定するようにした。
- 「在宅勤務」という言い換え質問を評価ケースへ追加した。
- 検索時だけ `在宅勤務` を `リモートワーク` へ置き換える用語正規化を追加した。
- 無関係な質問として、賞与の支給月と社内Wi-Fiのパスワードを評価ケースへ追加した。
- LLMの `temperature` を0に固定し、承認者・期限・数値を省略しない指示をプロンプトへ追加した。
- RAG評価は6件すべて成功し、pytestは16件成功、Ruffも成功した。

### 言い換え対応で確認したこと

最初に「在宅勤務は週に何日までできますか？」を追加したときは、正しい `リモートワーク規定` が検索結果の1位だったが、関連度は0.5501で、しきい値0.6を超えられず評価は3/4になった。

しきい値を0.54へ下げる案も検討したが、無関係な質問の関連度が次の値だった。

```text
賞与は何月に支給されますか？          0.5921
社内Wi-Fiのパスワードは何ですか？    0.5966
```

しきい値を下げると、これらの質問へ誤って回答する可能性があるため、しきい値は0.6のまま維持した。
代わりに、検索前の質問だけを用語正規化し、回答生成には元の質問を渡すようにした。

```text
在宅勤務は週に何日までできますか？
                 ↓ 検索時だけ置換
リモートワークは週に何日までできますか？
```

### 回答内容の評価強化

残業ケースでは、出典が正しくても回答が「部長の承認」になったり、「課長」が省略されたりすることがあった。
以前は必須キーワードが空だったため、この誤りを検出できなかった。

```json
"expected_answer_keywords": ["課長", "人事部"]
```

キーワード判定を追加したことで不完全な回答をNGにできるようになった。
さらに、生成結果の揺れと重要情報の省略を抑えるため、`temperature=0` と回答精度に関するプロンプト指示を追加した。

### 最終確認

```text
uv run pytest                         16 passed
uv run ruff check .                  success
uv run python -m scripts.check_env --skip-ollama
                                      success
make eval                            6/6 passed
```

### 次にやること

1. 用語の言い換えが増えた場合に、`RETRIEVAL_QUERY_ALIASES` をどのように管理するか検討する。
2. 有給休暇、経費精算、障害対応、セキュリティポリシーの評価ケースを少しずつ追加する。
3. PDF由来の出典タイトルとページ番号を評価するケースを追加する。
4. LangChainの非推奨警告に対応するため、`langchain-chroma` への移行を別作業として行う。

## 2026/07/20

### 今日の到達点

- ローカルの `main` ブランチを `origin/main` と同期した。
- 根拠不足時の回答抑制とRAG評価CLIを含む3コミットをローカルへ取り込んだ。
- OllamaへEmbeddingモデルの `nomic-embed-text` をダウンロードした。
- `uv run pytest` は15件成功し、`uv run ruff check .` も成功した。
- 新しいEmbeddingモデルでChromaDBを再生成し、RAG評価が3件すべて成功することを確認した。

### 発生した問題と原因

最初の `make eval` では、次のエラーが発生した。

```text
Collection expecting embedding with dimension of 3072, got 768
```

既存のChromaDBには、以前のEmbeddingモデル `llama3.2` で作成した3072次元のベクトルが保存されていた。
一方、現在の `nomic-embed-text` は768次元のベクトルを生成するため、古いベクトルと新しい質問ベクトルを比較できなかった。

### 対応内容

- 既存の `chroma_db` を `/private/tmp/rag-chatbot-chroma-3072-backup-20260720` へ退避した。
- `make eval` を再実行し、`nomic-embed-text` 用の新しい `chroma_db` を生成した。
- 元のDBは削除せず、一時バックアップとして残した。
- 以前にPDFを取り込んでいた場合は、新しいDBへの再取込みが必要になる。

### RAG評価結果

```text
[OK] remote_work_days
[OK] overtime_over_45_hours
[OK] cafeteria_curry_price

3/3 passed
```

- リモートワークの質問では回答が生成され、出典に `リモートワーク規定` が含まれた。
- 45時間を超える残業の質問では回答が生成され、出典に `残業申請ルール` が含まれた。
- 社員食堂の質問では、根拠不足メッセージが返り、出典は空になった。

### 次にやること

1. `evals/rag_cases.json` が評価用の正解表であることを確認する。
2. `scripts/evaluate_rag.py` の `source_titles()`、`evaluate_case()`、`main()` を順番に理解する。
3. 評価結果が3/3になるまでの処理の流れを説明できるようにする。
4. 言い換え、曖昧な質問、無関係な質問、PDF出典などの評価ケースを追加する。
5. LangChainの非推奨警告に対応するため、将来的に `langchain_community.vectorstores.Chroma` から `langchain-chroma` へ移行する。

## 2026/07/09

### 今日の到達点

- `README.md` を読んで、RAGアプリ全体の概要を確認した。
- フォルダ構成の役割を整理した。
- `main_api.py` の `ask`、FastAPI、API、Pydantic の意味を確認した。

### 理解したこと

- `rag_app.py` は人がブラウザから使うStreamlit画面。
- `main_api.py` は他のプログラムから使うFastAPIの入口。
- `services/rag_service.py` はRAGの中心処理。
- `scripts/` はPDF取込や環境確認などの補助コマンド。
- `tests/` はRAG処理や環境が壊れていないか確認する場所。
- APIは、別のプログラムからこのRAGアプリの機能を使うための入口。
- FastAPIは、PythonでAPIを作るためのフレームワーク。
- `POST /ask` は、質問を受け取って回答を返すAPIの入口。
- `ask()` は、`/ask` に送られた質問を受け取り、RAGチェーンを呼び出して回答を返す関数。
- Pydanticは、APIに入ってくるデータとAPIから返すデータの形を定義するために使っている。
- `AskRequest` は、APIに送られてくる質問データの形。
- `AskResponse` は、APIが返す回答データの形。

### 次にやること

1. `main_api.py` の処理を、上から順に小分けで理解する。
2. `rag_app.py` と `main_api.py` の違いを説明できるようにする。
3. `services/rag_service.py` で、質問がRAG回答になる流れを追う。
4. 理解できたら、根拠不足時の回答抑制を実装する。

## 2026/07/15

### 今日の到達点

- FastAPIの `/docs` 画面を開き、`GET /` と `POST /ask` が `main_api.py` から自動生成されていることを確認した。
- `POST /ask` から実際に質問し、`answer` と `sources` の意味を確認した。
- 関係ない質問でも近い文書が返る問題を確認した。
- Embeddingモデルを `llama3.2` から `nomic-embed-text` に変更した。
- 検索結果に関連度のしきい値を追加した。
- 検索結果が0件の場合は、LLMに回答させず「資料内に十分な根拠が見つかりませんでした。」を返すようにした。
- `evals/rag_cases.json` と `scripts/evaluate_rag.py` を追加し、RAGの回答可否と出典を確認できるようにした。

### 確認したこと

- `リモートワークは週何日までですか？` では回答が返り、出典に `リモートワーク規定` が含まれる。
- `社員食堂のカレーはいくらですか？` では回答抑制され、`sources` は空になる。
- Streamlit画面でも、リモートワーク質問では回答と出典バッジが表示され、社員食堂の質問では根拠不足メッセージのみ表示される。
- `uv run python -m scripts.evaluate_rag` は3件成功。
- `uv run pytest` は15件成功。
- `uv run ruff check .` は成功。

### 注意

- 既存の8000番ポートのサーバーが停止しにくい状態だったため、検証は `http://127.0.0.1:8001/docs` で行った。

### 次回開始メモ

次回は、評価スクリプトの理解から再開する。

1. `evals/rag_cases.json` が「正解表」であることを復習する。
2. `scripts/evaluate_rag.py` を上から小分けで確認する。
3. `source_titles()`、`evaluate_case()`、`main()` の順に読む。
4. `uv run python -m scripts.evaluate_rag` の出力とコードの対応を確認する。
5. 理解できたら、評価スクリプト追加分をコミットしてpushする。

現在の未コミット作業は、RAG評価用の正解表・採点スクリプト・README/Makefile/開発ログ更新。

## 2026/06/25

### 今日の到達点

- `rag-chatbot` を private GitHub リポジトリとして管理する状態にした。
- ローカルの作業内容を GitHub の `main` ブランチへ push した。
- ローカルと GitHub は同期済みで、作業ツリーは clean。

### ここまでに決めたこと

- このリポジトリは、IT運用ナレッジ検索用のRAGチャットボットとして育てる。
- まずは private で管理し、public 公開はREADME・画面・安全確認が整ってから判断する。
- Claude は仕様整理、README改善、記事案、ポートフォリオとしての見せ方を担当する。
- Codex は実装、テスト、デバッグ、ローカル検証、Git管理を担当する。
- PDFや `.env`、`chroma_db/` など、ローカル情報や機密情報につながるものはコミットしない。

### 実装済み

- Streamlit 画面からRAGチャットを使える。
- FastAPI の `POST /ask` から質問できる。
- RAG共通処理を `services/rag_service.py` に整理した。
- ChromaDBへのサンプル文書の重複登録を防止した。
- 回答に出典タイトルと本文抜粋を含めるようにした。
- Streamlit画面に出典バッジを表示できるようにした。
- `docs/` 配下のPDFをチャンク分割してChromaDBへ取り込めるようにした。
- PDF取込コマンドとして `make ingest` を追加した。
- PDF由来の出典にはページ番号を含め、画面では `manual p.1` のように表示できるようにした。
- PDF本体はGit管理対象外にした。
- テストと静的解析を追加・実行した。

### 確認済みコマンド

```bash
uv run ruff check .
uv run pytest
uv run python -m scripts.check_env --skip-ollama
uv run python -m scripts.ingest_pdf docs/
git status
git push origin main
```

### 主なコミット

```text
b1ccc1e feat: add PDF ingestion command
51a2507 feat: return RAG sources in answers
7e8bf69 docs: update project status in README
1e3495f fix: prevent duplicate Chroma sample documents
516cdc4 docs: translate AI collaboration guidelines to Japanese
409155f docs: add AI collaboration guidelines
```

### 現在の状態

- GitHub リポジトリ: `shohei-saito07/rag-chatbot`
- 可視性: private
- ブランチ: `main`
- ローカルとGitHub: 同期済み
- 作業ツリー: clean

### 次にやること

1. 機能追加の前に、コード理解回を1回挟む。
2. `README.md`、`rag_app.py`、`services/rag_service.py`、`main_api.py`、`tests/test_rag_service.py` の役割を自分の言葉で説明できるようにする。
3. 「質問したら何が起きるか」「ChromaDBは何をしているか」「出典表示はどこで作っているか」を説明できるようにする。
4. その後、根拠が弱いときに無理に回答しない仕組みを入れる。
5. READMEと画面スクリーンショットを整え、ポートフォリオとして見せやすくする。
6. 画面構成や文言を業務アプリらしく磨く。

### 注意

- 実データのPDF、会社名、顧客名、社内案件情報、個人情報は入れない。
- public 公開前には `.env`、`docs/` 配下のPDF、`chroma_db/` が含まれていないことを必ず確認する。
- 案件固有名などの公開NG情報は、このリポジトリにもREADMEにも含めない。
