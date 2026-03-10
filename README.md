# no.1-embedding-playground

OCI GenAI の Embedding モデル（Cohere embed-v4.0）を使った、埋め込みベクトルの挙動を検証するためのプレイグラウンドです。

## 前提条件

- Python 3.12 以上
- OCI CLI の設定済み認証情報（`~/.oci/config`）
- OCI GenAI サービスへのアクセス権限

## セットアップ

### 1. 環境変数の設定

`.env.example` をコピーして `.env` を作成し、各値を設定します。

```bash
cp .env.example .env
```

主な設定項目:

| 変数名 | 説明 | デフォルト値 |
|--------|------|-------------|
| `OCI_CONFIG_PATH` | OCI 認証情報ファイルのパス | `~/.oci/config` |
| `OCI_CONFIG_PROFILE` | OCI プロファイル名 | `DEFAULT` |
| `OCI_CONFIG_COMPARTMENT` | OCI コンパートメント OCID | — |
| `OCI_SERVICE_ENDPOINT` | OCI GenAI 推論エンドポイント | — |
| `OCI_REGION` | OCI リージョン | `ap-osaka-1` |
| `EMBEDDING_MODEL_ID` | 埋め込みモデル ID | `cohere.embed-v4.0` |
| `EMBEDDING_DIMENSION` | ベクトル次元数 | `1536` |
| `WEBAPP_PORT` | アプリのポート番号 | `5001` |

### 2. 依存パッケージのインストール

```bash
pip install -r requirements.txt
```

## 起動方法

### ローカル開発（Flask 開発サーバー）

```bash
bash scripts/start.sh dev
```

デバッグモードで `http://localhost:5001` に起動します。

### プロダクション（Gunicorn）

```bash
bash scripts/start.sh prod
```

Gunicorn（gevent ワーカー × 2）で起動します。

### Docker

```bash
docker-compose up
```

OCI 認証情報（`~/.oci`）を読み取り専用でマウントし、ポート 5001 で起動します。

## テスト

```bash
pytest tests/
```

## リンティング

```bash
ruff check .
```
