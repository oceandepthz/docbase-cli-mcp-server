# docbase-mcp

`docbase-mcp` は、公式の `docbase` CLI を MCP サーバとして公開する Python パッケージです。

このリポジトリは **DocBase API を直接呼ばず**、`docbase` コマンドを subprocess で実行し、その結果を MCP ツールの返り値として整形して返します。認証方式はアクセストークンのみを前提とし、`stdio` と `streamable-http` の両方に対応します。

## 何をするプロジェクトか

- 既存の DocBase CLI をそのまま活かして MCP ツール群を提供する
- ローカル起動向けの `stdio` と HTTP 配信向けの `streamable-http` を両立する
- MCP ツール入力を Pydantic で検証し、DocBase CLI の実行結果を共通フォーマットで返す

## リポジトリ構成

| パス | 役割 |
| --- | --- |
| `src/docbase_mcp/server.py` | `FastMCP` の生成、ツール登録、ランタイム引数解析、HTTP transport security 設定 |
| `src/docbase_mcp/models.py` | ツール入力モデル、enum、共通レスポンス `DocBaseCommandResult` |
| `src/docbase_mcp/commands.py` | DocBase CLI 向けの argv を組み立てる `build_*_command` 群 |
| `src/docbase_mcp/runner.py` | `docbase` 実行ファイルの解決、環境変数検証、subprocess 実行、JSON/テキスト出力の解釈 |
| `src/docbase_mcp/errors.py` | 利用者に返す実行時エラー定義 |
| `tests/test_commands.py` | argv 生成のユニットテスト |
| `tests/test_runner.py` | runner の環境変数・出力処理・エラー処理のユニットテスト |
| `tests/test_server.py` | ツール配線、HTTP ヘッダー由来のトークン上書き、ランタイム設定のテスト |
| `pyproject.toml` | パッケージ定義、依存、pytest 設定、エントリーポイント |
| `Dockerfile` | `streamable-http` 前提の実行イメージ定義 |

## 動作の流れ

1. MCP クライアントがツールを呼び出す
2. `models.py` の Pydantic モデルで入力を検証する
3. `commands.py` が `docbase` CLI の引数配列を構築する
4. `runner.py` が必要な環境変数を確認したうえで subprocess を起動する
5. 実行結果を `DocBaseCommandResult` として返す

返り値の基本形は次のとおりです（`docbase_download_attachment` は後述のとおり MCP ネイティブ content を返します）。

```json
{
  "command": ["posts", "search", "--page", "1"],
  "data": {}
}
```

- `command`: 実行した `docbase` CLI 引数
- `data`: JSON を返すコマンドはパース済みオブジェクト、削除系などはテキスト出力または空出力

## 提供している MCP ツール

| 分類 | ツール |
| --- | --- |
| 投稿 | `docbase_search_posts`, `docbase_get_post`, `docbase_create_post`, `docbase_update_post`, `docbase_delete_post`, `docbase_archive_post`, `docbase_unarchive_post` |
| コメント | `docbase_list_comments`, `docbase_create_comment`, `docbase_delete_comment` |
| ユーザー | `docbase_search_users`, `docbase_get_current_user_profile`, `docbase_get_user_groups`, `docbase_delete_user` |
| グループ | `docbase_search_groups`, `docbase_get_group`, `docbase_create_group`, `docbase_add_group_users`, `docbase_remove_group_users` |
| タグ / 添付ファイル | `docbase_list_tags`, `docbase_upload_attachment`, `docbase_download_attachment` |
| グッジョブ | `docbase_list_good_jobs`, `docbase_create_good_job`, `docbase_delete_good_job` |

### 添付ファイルツールの入出力

`docbase_upload_attachment` はクライアント側のローカルファイルパスではなく、添付本体を受け取ります。

| フィールド | 必須 | 説明 |
| --- | --- | --- |
| `file_name` | 必須 | 添付ファイル名。ディレクトリ区切りは不可 |
| `mime_type` | 任意 | 例: `image/png`。受け付けますが現状 DocBase CLI へは渡していません（CLI がファイル名から判定します） |
| `content` | 必須 | Base64 エンコードしたファイル内容 |

`docbase_download_attachment` はクライアント指定の保存パスを受け取らず、MCP ネイティブ content を返します。

| 添付種別 | MCP content |
| --- | --- |
| 画像 | `ImageContent { type: "image", data, mimeType }` |
| 非画像 | `EmbeddedResource { type: "resource", resource: BlobResourceContents { uri, blob, mimeType } }` |

あわせて `structuredContent` には次の metadata を残します。

| フィールド | 説明 |
| --- | --- |
| `command` | 実行した `docbase` CLI 引数 |
| `attachment.attachment_id` | DocBase の添付 ID |
| `attachment.file_name` | 返却するファイル名 |
| `attachment.mime_type` | 返却 content の MIME type |
| `attachment.size_bytes` | デコード後のバイト数 |

upload / download のどちらも、サーバは処理中だけ一時ファイルを作成し、DocBase CLI 実行後に削除します。

## 前提条件

ローカル実行では次が必要です。

- Python 3.14 以上
- `uv`
- Node.js / npm
- 公式 DocBase CLI (`@krayinc/docbase-cli`)

## セットアップ

### 1. DocBase CLI をインストール

```powershell
npm install --ignore-scripts -g @krayinc/docbase-cli
```

### 2. Python 依存を同期

```powershell
uv sync --dev
```

### 3. 必須の認証情報を用意

このサーバは実行時の環境変数から認証情報を受け取ります。

| 変数名 | 必須 | 用途 |
| --- | --- | --- |
| `DOCBASE_TEAM_DOMAIN` | 必須 | DocBase チームドメイン |
| `DOCBASE_TOKEN` | 必須 | DocBase アクセストークン |

## MCP ランタイム環境変数

| 変数名 | 必須 | 既定値 | 用途 |
| --- | --- | --- | --- |
| `DOCBASE_MCP_TRANSPORT` | 任意 | `stdio` | `stdio` または `streamable-http` |
| `DOCBASE_MCP_HOST` | 任意 | `127.0.0.1` | HTTP モードの bind ホスト |
| `DOCBASE_MCP_PORT` | 任意 | `8000` | HTTP モードの bind ポート |
| `DOCBASE_MCP_ALLOWED_HOSTS` | 任意 | なし | HTTP モードで許可する `Host` ヘッダー。カンマ区切り、`:*` のポートワイルドカード可 |
| `DOCBASE_MCP_ALLOWED_ORIGINS` | 任意 | なし | HTTP モードで許可する `Origin` ヘッダー。カンマ区切り |
| `DOCBASE_MCP_DISABLE_DNS_REBINDING_PROTECTION` | 任意 | `false` | 信頼できる環境で DNS rebinding protection を無効化 |

`DOCBASE_MCP_DISABLE_DNS_REBINDING_PROTECTION` は `1` / `true` / `yes` / `on` で有効になります。

## ローカル実行

### stdio モード

既定の transport は `stdio` です。

```powershell
uv run docbase-mcp
```

または:

```powershell
uv run python -m docbase_mcp
```

### streamable-http モード

```powershell
uv run docbase-mcp --transport streamable-http --host 127.0.0.1 --port 8000
```

エンドポイント:

```text
http://127.0.0.1:8000/mcp
```

HTTP モードでは、各リクエストの `X-DOCBASE-TOKEN` ヘッダーで `DOCBASE_TOKEN` を上書きできます。`DOCBASE_TEAM_DOMAIN` は常にサーバ側の環境変数で設定してください。

## MCP クライアント連携

### stdio で使う場合

プロセスを直接起動する MCP クライアントでは、サーバ起動時の `env` に DocBase 認証情報を渡します。

```json
{
  "mcpServers": {
    "docbase": {
      "command": "uv",
      "args": ["run", "docbase-mcp"],
      "cwd": "C:\\path\\to\\docbase-mcp",
      "env": {
        "DOCBASE_TEAM_DOMAIN": "your-team",
        "DOCBASE_TOKEN": "your-access-token"
      }
    }
  }
}
```

### HTTP で使う場合

HTTP 対応クライアントでは、MCP サーバ URL を指定します。

```text
http://127.0.0.1:8000/mcp
```

この場合:

- `DOCBASE_TEAM_DOMAIN` は MCP サーバ側に置く
- `DOCBASE_TOKEN` はサーバ側環境変数、または各リクエストの `X-DOCBASE-TOKEN` ヘッダーで渡せる

## Docker

このリポジトリの `Dockerfile` は、次を含む実行イメージを作成します。

- Python 実行環境
- `uv`
- Node.js / npm
- `@krayinc/docbase-cli`
- このリポジトリの Python パッケージ

### build

```powershell
docker build -t docbase-mcp .
```

### run

```powershell
docker run --rm -p 8000:8000 `
  -e DOCBASE_TEAM_DOMAIN=your-team `
  -e DOCBASE_TOKEN=your-access-token `
  docbase-mcp
```

Docker イメージの既定値:

- `DOCBASE_MCP_TRANSPORT=streamable-http`
- `DOCBASE_MCP_HOST=0.0.0.0`
- `DOCBASE_MCP_PORT=8000`

既定のエンドポイント:

```text
http://localhost:8000/mcp
```

コンテナ内ポートも変更したい場合は `DOCBASE_MCP_PORT` を合わせて設定してください。

```powershell
docker run --rm -p 9000:9000 `
  -e DOCBASE_TEAM_DOMAIN=your-team `
  -e DOCBASE_TOKEN=your-access-token `
  -e DOCBASE_MCP_PORT=9000 `
  docbase-mcp
```

## LibreChat 連携

LibreChat で `type: "streamable-http"` を使う場合、LibreChat は **すでに起動している HTTP サーバ** に接続します。トークンは **ユーザーごとに `X-DOCBASE-TOKEN` ヘッダーで渡す方式**を推奨します。この方式ではサーバ側に共有トークンを置かず、各ユーザーが自分の DocBase 権限で操作できます。チームドメインは常にサーバ側に設定します。

### Compose 例

```yaml
services:
  docbase-mcp:
    image: docbase-mcp
    pull_policy: never
    environment:
      DOCBASE_TEAM_DOMAIN: your-team
      DOCBASE_MCP_PORT: "8025"
      DOCBASE_MCP_ALLOWED_HOSTS: "docbase-mcp:*"
    networks:
      - librechat_default
```

### LibreChat MCP 設定例（ユーザーごとにトークンを渡す）

```yaml
docbase:
  type: "streamable-http"
  url: "http://docbase-mcp:8025/mcp"
  headers:
    X-DOCBASE-TOKEN: "{{DOCBASE_TOKEN}}"
  customUserVars:
    DOCBASE_TOKEN:
      title: "DocBase API Access Token"
      description: "Get your DocBase API key <a href='https://your-team.docbase.io/settings/tokens' target='_blank'>here</a>."
```

### LibreChat 利用時の注意

- `DOCBASE_TEAM_DOMAIN` はサーバコンテナ側に置く（トークンと違い、ヘッダーでは上書きできない）
- `DOCBASE_TOKEN` はサーバ側に置かず、`customUserVars` で各ユーザーが入力し `X-DOCBASE-TOKEN` ヘッダーとして送る
- `{{DOCBASE_TOKEN}}` は `customUserVars` のキー名と対応する。ユーザーが値を未設定のままツールを呼ぶとヘッダーが空になり、コマンドは「`DOCBASE_TOKEN` 未設定」エラーになる
- 単一テナントで全員が同じトークンで良ければ、`headers` / `customUserVars` を省き、サーバ側 `environment` に `DOCBASE_TOKEN` を1つ置く簡易構成も可能（この場合 `X-DOCBASE-TOKEN` は不要）
- Docker ネットワーク上のサービス名で接続する場合は、`DOCBASE_MCP_ALLOWED_HOSTS` にそのホスト名を含める（例: `docbase-mcp:*`）
- 信頼できる内部ネットワークでのみ、`DOCBASE_MCP_DISABLE_DNS_REBINDING_PROTECTION=true` で Host/Origin チェックを無効化できる

## 開発・テスト

```powershell
uv sync --dev
uv run pytest
uv run pytest tests/test_server.py::test_parse_runtime_options_defaults_to_stdio
uv build
```

テストは主にユニットテストで、fake process や monkeypatch を使って command builder、runner、server の責務ごとに検証します。DocBase API や実際の DocBase チームに対する統合テストは含んでいません。

## 明示的にエラーとして扱うケース

- `DOCBASE_TEAM_DOMAIN` が未設定
- `DOCBASE_TOKEN` が未設定
- `docbase` 実行ファイルが見つからない
- `docbase` CLI が非 0 で終了した
- `docbase` CLI の標準出力が JSON として解釈できない
- `docbase` CLI 実行がタイムアウトした

## 制限事項

- `docbase auth login` はサポートしていません
- 認証方式はアクセストークンのみです
- DocBase API を直接呼ぶ設計ではありません
