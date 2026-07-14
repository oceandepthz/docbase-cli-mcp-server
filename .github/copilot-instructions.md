# Copilot 向けリポジトリ指示

## コマンド

| 用途 | コマンド |
| --- | --- |
| 開発依存の同期 | `uv sync --dev` |
| ローカル実行用の DocBase CLI をインストール | `npm install --ignore-scripts -g @krayinc/docbase-cli` |
| stdio モードでサーバを起動 | `uv run docbase-mcp` |
| streamable-http モードでサーバを起動 | `uv run docbase-mcp --transport streamable-http --host 127.0.0.1 --port 8000` |
| テストを一括実行 | `uv run pytest` |
| 単一テストを実行 | `uv run pytest tests/test_server.py::test_docbase_list_tags_uses_x_docbase_token_header_when_both_are_present` |
| Python パッケージをビルド | `uv build` |
| Docker イメージをビルド | `docker build -t docbase-mcp .` |

手動でサーバを起動する場合は `DOCBASE_TEAM_DOMAIN` と `DOCBASE_TOKEN` が必須です。`Dockerfile` では Node.js / npm、`uv`、`@krayinc/docbase-cli` を同梱し、既定で `streamable-http` を `8000` 番ポートで公開します。

## 高レベルアーキテクチャ

- このリポジトリは **DocBase API を直接呼ばず**、公式の `docbase` CLI をラップして MCP ツールとして公開します。
- `src/docbase_mcp/server.py` が中核です。`FastMCP` インスタンスの生成、ランタイム引数の解析、transport security の設定、各 MCP ツールの登録をまとめて担当します。`docbase_mcp:main` と `python -m docbase_mcp` の両方がここに流れ込みます。
- `src/docbase_mcp/models.py` はツール入力モデルと共通返却型 `DocBaseCommandResult` の定義場所です。CLI 引数へ変換する前のバリデーションはここで完結します。
- `src/docbase_mcp/commands.py` は argv 変換層です。各 `build_*_command` 関数が、検証済みモデルを `docbase` CLI のサブコマンドとオプション配列に変換します。
- `src/docbase_mcp/runner.py` だけが実際に `docbase` 実行ファイルを起動します。実行ファイル解決、認証用環境変数の検証、リクエスト単位の env override 適用、JSON/テキスト出力の解釈、`errors.py` の例外変換をここで行います。
- `tests/test_commands.py`、`tests/test_runner.py`、`tests/test_server.py` はこの分割に対応しており、argv 構築、subprocess/env の扱い、MCP/ランタイム配線をそれぞれ検証します。

## 主要な規約

- 新しいツールやオプションを追加するときは、基本的に `models.py` → `commands.py` → `server.py` → 対応する `tests/` の順で変更を揃えます。
- `server.py` のツール関数は薄く保ちます。CLI 引数構築と runner 呼び出しに集中させ、返り値は `DocBaseCommandResult` の `{ command, data }` 形式を維持します。
- JSON を返す CLI は `runner.run_json(...)`、削除・アーカイブ・ダウンロードのようにテキストまたは空出力が主な結果になる CLI は `runner.run_output(...)` を使います。
- 入力は `ToolInputModel` 継承の Pydantic モデルで受けます。余計なフィールドは禁止され、文字列の前後空白は自動で除去されます。`SortOrder` や `PostScope` のような既存 enum を優先して使ってください。
- `body` と `body_file` の相互排他、更新時の `draft` / `notice` の tri-state 挙動のような入力ルールは `models.py` の validator に置きます。
- HTTP モードのトークン上書きは `X-DOCBASE-TOKEN` ヘッダーだけを参照し、その値をそのリクエストの CLI 実行時だけ `DOCBASE_TOKEN` の env override として渡します。
- transport security の調整は `parse_runtime_options(...)` と `configure_runtime(...)` に寄せます。localhost 向けの allowed hosts / origins は DNS rebinding protection が無効化されない限り自動でマージされます。
- MCP ツール追加時は `_read_only_annotations(...)` と `_write_annotations(...)` を使い、read-only / destructive のヒントを既存方針に合わせます。
- 既存テストは本物の DocBase CLI や実ネットワークではなく、fake process や monkeypatch を使うユニットテスト中心です。同じ粒度で追加するのが基本です。
