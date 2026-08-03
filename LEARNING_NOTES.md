# 学習メモ

このファイルには、コードを確認して理解できた内容を随時記録する。

## RAG評価CLI

### 目的

RAGへ評価用の質問を自動で入力し、実際の回答と出典が期待した条件を満たすか確認する。

### 関係するファイル

- `evals/rag_cases.json`: 評価用の問題と採点条件
- `scripts/evaluate_rag.py`: 評価問題の読込み、RAGの実行、採点、結果表示
- `services/rag_service.py`: 実際に質問を検索し、回答と出典を返すRAG本体
- `Makefile`: `make eval` の実行コマンドを定義

### 評価問題の項目

- `id`: 評価問題を区別する名前
- `question`: RAGへ入力する質問
- `should_answer`: 資料を根拠に回答すべきか
- `expected_source`: 期待する出典名
- `expected_answer_keywords`: 回答に含まれてほしい重要な言葉

### 処理の開始点

`scripts/evaluate_rag.py` をコマンドで実行すると、ファイル末尾から処理が始まる。

```python
if __name__ == "__main__":
    raise SystemExit(main())
```

`main()`を実行し、全件成功なら終了コード`0`、失敗があれば`1`をコマンド側へ返す。

### `load_cases()`

`evals/rag_cases.json`を文字列として読み込み、`json.loads()`でPythonのリストと辞書へ変換する関数。

JSONからは質問だけでなく、`should_answer`、`expected_source`、`expected_answer_keywords`などの採点条件もまとめて読み込む。その後、各評価問題の`question`をRAGへ入力する。

```text
JSONファイルを読む
↓
Pythonで扱えるリストと辞書に変換する
↓
評価問題をcasesへ入れる
```

### 現在までに理解した流れ

```text
make eval
↓
scripts/evaluate_rag.pyを実行
↓
main()を呼ぶ
↓
load_cases()で評価問題を読み込む
↓
create_rag_chain()でRAGを準備する
```

### `cases`と`case`

- リストは、複数のデータを順番にまとめるPythonの入れ物。
- `cases`は、JSONから読み込んだ複数の評価問題をまとめたリスト。
- `case`は、`cases`から1件ずつ取り出した評価問題の辞書。
- `cases`と`case`はPythonの命令ではなく、開発者が付けた変数名。

```python
for case in cases:
```

この文は、`cases`に入っている評価問題を1件ずつ`case`へ取り出して処理する。

### `evaluate_case(chain, case)`

評価問題1件を実行して採点する関数。

- `chain`: 質問に回答するRAG
- `case`: 今回採点する評価問題1件

呼び出し側から渡した2つの値を、関数定義の`chain`と`case`が同じ順番で受け取る。

`evaluate_case()`は最後に次の3つを返す。

```python
return not errors, errors, result
```

- `not errors`: 失敗理由が空なら`True`、入っていれば`False`。呼び出し側の`ok`で受け取る。
- `errors`: 採点で見つかった失敗理由のリスト。
- `result`: RAGが返した回答と出典。

### RAGへの質問

```python
result = chain.invoke(str(case["question"]))
```

- `case["question"]`: 評価問題から質問文を取り出す。
- `str(...)`: 質問を文字列として扱う。
- `chain.invoke(...)`: RAGへ質問を渡して実行する。
- `result`: RAGから返った回答と出典を保存する。

`result`全体は辞書で、データの種類は次のように分かれる。

- `result`: 回答と出典をまとめた辞書 `{}`
- `answer`: 回答文の文字列 `""`
- `sources`: 複数の出典をまとめたリスト `[]`
- 出典1件分: タイトルなどをまとめた辞書 `{}`

```python
answer = str(result.get("answer", ""))
```

`result.get("answer", "")`は辞書から`answer`を取り出す。`answer`が存在しない場合はエラーにせず、2番目に指定した空文字`""`を返す。

### `source_titles(result)`

`result`の`sources`リストから、各出典の`title`だけを取り出し、タイトルのリストへ整形する。

```python
if isinstance(source, dict)
```

この条件は、出典1件の`source`が辞書であることを確認する。辞書だけを処理することで、辞書用の`source.get(...)`を安全に呼び出せる。

### `errors`リスト

```python
errors: list[str] = []
```

採点で見つかった失敗理由を文字列として保存するリストを作る。作成時点では空で、問題が見つかると`errors.append(...)`で失敗理由を追加する。

### `INSUFFICIENT_CONTEXT_MESSAGE`

```python
INSUFFICIENT_CONTEXT_MESSAGE = "資料内に十分な根拠が見つかりませんでした。"
```

回答するための根拠が足りない場合に使う共通メッセージの定数。RAG本体はこのメッセージを回答として返し、評価CLIは実際の回答がこのメッセージと一致するか確認する。

### 回答すべき質問の根拠不足判定

```python
if case["should_answer"]:
    if answer == INSUFFICIENT_CONTEXT_MESSAGE:
        errors.append("回答すべき質問が根拠不足として扱われました。")
```

`should_answer`が`true`の評価問題では、RAGが回答することを期待している。それにもかかわらず、実際の回答が根拠不足メッセージだった場合は、期待と実際が一致していないため採点エラーを追加する。

### 出典タイトルの流れ

RAG本体は検索した文書の`metadata["source"]`を、RAG結果の`result["sources"]`内に`title`として入れる。

```text
result["sources"]
↓
各出典のtitleをsource_titles(result)で取り出す
↓
titlesへ保存する
```

`titles`は取り出し元ではなく、取り出したタイトルを保存するリスト。

### 出典とは

出典は、RAGが回答を作るときに根拠として使った文書。例えば「リモートワークは週3日までです」という回答では、「リモートワーク規定」が出典になる。

このアプリは根拠付きで回答することが目的なので、回答文があっても出典がなければ評価NGとする。

### 期待する出典の確認

`expected_source`は、評価用JSONに書かれた期待する出典名。実際の出典タイトル一覧`titles`に`expected_source`が含まれていない場合は、出典が一致していないため評価エラーになる。

評価エラーメッセージはRAGの回答`answer`を書き換えず、`errors`リストへ追加する。

### 期待キーワードの確認

`for`文は`answer`をループするのではなく、評価用JSONの`expected_answer_keywords`から期待キーワードを1件ずつ取り出す。それぞれのキーワードがRAGの回答`answer`に含まれるか確認し、含まれていなければ`errors`へ追加する。

`normalize_text()`は、回答や期待キーワードから空白と改行を取り除いて比較しやすくする。空白の違いだけで評価NGになることを防ぐ。

### 回答すべきでない質問の判定

`should_answer`が`false`の評価問題では、資料に根拠がないため、RAGが根拠不足メッセージを返すことを期待する。具体的な回答を返した場合は、資料にない情報へ回答したことになるため評価エラーを追加する。

`should_answer: false`は、評価CLIが実行中に決める値ではなく、人が資料を確認して評価用JSONへ事前に書く期待結果。

回答すべきでない評価問題では、次の2点を独立して確認する。

- 根拠不足メッセージではなく、具体的な回答を返したらエラー。
- 出典タイトルが1件以上あったらエラー。

具体的な回答と出典の両方があれば、`errors`へ2件の失敗理由が追加される。

### 合格件数の初期化

```python
passed = 0
```

評価を始める前は合格した問題がまだないため、合格件数を`0`で初期化する。各問題の`ok`が`True`なら、`passed += 1`で合格件数を1つ増やす。

### OKとNGの表示

```python
marker = "OK" if ok else "NG"
```

`ok`が`True`なら`marker`へ`"OK"`、`False`なら`"NG"`を入れる。評価結果を画面へ分かりやすく表示するための文字列。

```python
print(f"[{marker}] {case['id']}: {case['question']}")
```

評価結果の`OK`または`NG`、評価問題の識別名`id`、RAGへ入力した質問文`question`を1行にまとめて表示する。

```python
print(f"  answer: {result.get('answer')}")
```

RAGが返したPython辞書`result`から`answer`を取り出し、実際の回答文を画面へ表示する。辞書の形はJSONと似ているが、評価CLI内ではPythonの辞書として扱っている。

```python
", ".join(source_titles(result))
```

出典タイトルのリストを、カンマと空白で区切った1つの文字列へ変換する。複数の出典を1行で表示するために使う。

```python
", ".join(source_titles(result)) or "(none)"
```

出典リストが空の場合、`join()`の結果は空文字になる。空文字の代わりに`(none)`を表示し、出典がないことを分かりやすくする。

```python
for error in errors:
    print(f"  reason: {error}")
```

`errors`の失敗理由を1件ずつ取り出して表示する。失敗理由が2件なら2回繰り返し、それぞれを`reason:`付きで表示する。

```python
if ok:
    passed += 1
```

評価問題にエラーがなく`ok`が`True`なら、合格件数`passed`を1増やす。2問合格すれば`passed`は`2`になる。

```python
total = len(cases)
```

評価問題全体のリスト`cases`に入っている問題数を数え、総問題数として`total`へ保存する。3件なら`total`は`3`になる。

```python
print(f"\n{passed}/{total} passed")
```

合格件数と総問題数を`合格数/総数 passed`の形で表示する。全5問中4問合格なら`4/5 passed`と表示する。先頭の`\n`は表示前の改行。

```python
return 0 if passed == total else 1
```

合格件数と総問題数が同じなら、全問合格なので正常終了コード`0`を返す。1問でも不合格なら、失敗を示す終了コード`1`を返す。この値を`SystemExit(main())`がコマンド側へ伝える。

### 評価CLI全体の流れ

```text
評価用JSONから評価問題と採点条件を読み込む
↓
RAGを準備する
↓
各問題のquestionをRAGへ渡す
↓
返ってきた回答と出典を期待条件と比較する
↓
問題があればerrorsへ失敗理由を追加する
↓
問題ごとにOK／NG、回答、出典、失敗理由を表示する
↓
合格件数と総問題数を表示する
↓
全問合格なら0、1問でも評価NGなら1を返す
```

### 実際の評価結果

`uv run python -m scripts.evaluate_rag`を実行し、6問中5問が合格した。

```text
5/6 passed
```

`internal_wifi_password`は資料に答えがないため回答を抑制すべき問題だが、RAGが「リモートワーク規定」を出典に具体的な回答を返した。そのため、次の2件が`errors`へ追加されて評価NGになった。

- 回答すべきでない質問に回答している。
- 回答すべきでない質問に出典がある。

1問でも評価NGがあったため、評価CLIの終了コードは`1`になった。

回答を抑制すべき問題の期待結果は、値がすべて空になるわけではない。`answer`には根拠不足メッセージが入り、`sources`には空のリストが入る。

```python
{
    "answer": "資料内に十分な根拠が見つかりませんでした。",
    "sources": [],
}
```

### 検索しきい値だけでは分離できない例

Embedding比較CLIで関連度スコアを測定した。

```text
正しい有給質問: 0.6453
回答を抑制したいWi-Fi質問: 0.7609
現在のしきい値: 0.6
```

Wi-Fi質問は資料に答えがないが、関連語の影響でしきい値を超えた。一方、しきい値を`0.8`へ上げると、Wi-Fi質問だけでなく、正しい有給質問も除外される。

ここで比較しているのは「ベクトル値」そのものではなく、質問ベクトルと文書ベクトルの近さを表す関連度スコア。

そのため、検索スコアのしきい値だけでは「資料に答えがある質問」と「関連語はあるが答えがない質問」を完全に分離できない。

なお、Embedding比較CLIは測定後、Windowsで一時ChromaDBのファイルが使用中となり、削除時に`PermissionError`が発生した。この問題への対応は、後述の「Embedding比較CLIの保存方式」に記録した。

### 検索後の回答可否判定

追加判定ではChromaDBをもう一度検索するのではなく、最初の検索で見つかった文書に質問への答えとなる情報が実際に書かれているか確認する。

質問と同じ単語が文書に含まれていることと、質問への答えが書かれていることは別。Wi-Fiという単語があってもパスワードの情報がなければ、回答を抑制する。

検索文書に質問への答えがない場合の期待結果は、`answer`に根拠不足メッセージ、`sources`に空のリストが入る形。

```python
{
    "answer": INSUFFICIENT_CONTEXT_MESSAGE,
    "sources": [],
}
```

先に回帰テストを追加したところ、`answer`が根拠不足メッセージでも、現在の本体は検索文書を`sources`へ残すためテストが失敗した。期待結果と実際の差は、根拠不足なのに出典情報が返ること。

本体の`services/rag_service.py`へ、LLMの回答が根拠不足メッセージなら`sources`を空にして返す処理を追加した。`tests/test_rag_service.py`は実際の動作を変更するファイルではなく、その動作が正しいか確認するファイル。

次に、検索文書に質問への答えが明記されていない場合は、推測せず根拠不足メッセージだけを返すよう、LLMへのプロンプトを具体化する。

プロンプトの具体化と、根拠不足時に出典を空にする本体処理を追加した後、次を確認した。

```text
単体テスト: 17件成功
Ruff: 成功
RAG実評価: 6/6 passed
```

Wi-Fi質問では、関連文書は検索されたが、パスワードの答えが文書に明記されていないため、LLMが根拠不足メッセージを返した。本体処理がそれを検出し、`sources`を空にして返した。

今回の回答抑制は、次の2つの処理を組み合わせている。

1. プロンプトで、文書に根拠がない場合は根拠不足メッセージだけを返すようLLMへ指示する。
2. 本体で根拠不足メッセージを検出し、`sources`を空のリストにして返す。

評価CLIのコード理解、実行結果との対応確認、回答抑制の改善まで完了した。

## Embedding比較CLIの保存方式

比較用ChromaDBへ入れるデータは、6文書をEmbeddingモデルで変換した検索用の数値。Pythonのソースコードや元の文書とは別物。

通常のRAGアプリは、登録したPDFなどを次回も使うため、`persist_directory`を指定して `./chroma_db` へ保存する。

Embedding比較CLIは、実行するたびに同じ文書から検索用の数値を作り直す。比較終了後に数値を残す必要がないため、`persist_directory`を指定せず、メモリ上のChromaDBを使用する。

```text
通常アプリ: ディスクへ保存し、次回も再利用する
比較CLI:    実行中だけメモリに置き、終了時に破棄する
```

Windowsで発生した `PermissionError` は、一時DBファイルが使用中のまま削除されることが原因だった。メモリ型へ変更すると一時DBファイルを作らないため、ファイルの削除処理も不要になる。

残す必要があるのは `scripts/compare_embeddings.py` などのPythonソースコード。比較中に生成した検索用の数値は、次回の実行時に作り直せるため破棄してよい。

## CIについて

- CIは、GitHubへコードをpushしたときやPRを作ったときに、テストやRuffなどを自動実行する仕組み。
- CIがなくてもpublic公開はできるが、CIがあるとテストに合格していることをGitHub上で示せる。
