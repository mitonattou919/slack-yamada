# slack-yamada

Slack メンションで OpenAI GPT（on Azure AI Foundry）と対話し、GitHub Projects v2 の操作もできる AI Bot。
Azure Container Apps (ACA) 上で Socket Mode 動作するため、パブリック ingress は不要。

## 目次

- [アーキテクチャ概要](#アーキテクチャ概要)
- [技術スタック](#技術スタック)
- [前提条件](#前提条件)
- [セットアップ手順](#セットアップ手順)
- [開発ガイド](#開発ガイド)
- [デプロイ](#デプロイ)
- [運用](#運用)
- [シークレット管理](#シークレット管理)
- [ロードマップ](#ロードマップ)

---

## アーキテクチャ概要

```
Slack (Socket Mode)
        │ WebSocket
        ▼
 Azure Container Apps  ──── Managed Identity ────▶ Azure Key Vault
        │                                              (シークレット群)
        │ Private Endpoint
        ▼
 Azure AI Foundry (OpenAI GPT)

        │ HTTPS (GitHub API)
        ▼
 GitHub Projects v2 (GraphQL)
```

- **Socket Mode**: Slack 側から接続を張るので ACA への inbound 不要
- **Key Vault**: Managed Identity でアクセス、環境変数への直書きなし
- **Foundry**: VNet 内プライベートエンドポイント経由

### Azure リソース命名規則

`{type}-{workload}-{env}-{instance}` 形式（workload: `ymd`）

| リソース | 名前 |
|---|---|
| Resource Group | `rg-ymd-dev-001` |
| Key Vault | `kv-ymd-dev-001` |
| ACA Environment | `cae-ymd-dev-001` |
| Container App | `ca-ymd-dev-001` |
| Managed Identity | `id-ymd-dev-001` |
| Log Analytics | `log-ymd-dev-001` |
| VNet | `vnet-ymd-dev-001` |
| Container Registry | `acrymddev001` |

---

## 技術スタック

| レイヤー | 採用技術 |
|---|---|
| 言語 | Python 3.13+ |
| パッケージ管理 | uv |
| Slack SDK | slack-bolt (Socket Mode, async) |
| LLM | Azure AI Foundry (OpenAI GPT-5.4-nano) |
| GitHub 連携 | GitHub Apps + GraphQL |
| ホスティング | Azure Container Apps |
| コンテナレジストリ | Azure Container Registry (ACR) |
| シークレット管理 | Azure Key Vault (Managed Identity) |
| IaC | Bicep |

---

## 前提条件

ローカルに以下がインストール・ログイン済みであること:

| ツール | 確認コマンド | 最低バージョン |
|---|---|---|
| Azure CLI | `az --version` | 2.60+ |
| Python | `python --version` | 3.13+ |
| uv | `uv --version` | 0.4+ |
| Docker | `docker --version` | Phase 1b 以降 |

```bash
# Azure ログイン確認
az account show
```

---

## セットアップ手順

### インフラ構築（Phase 1b）

```bash
# Resource Group はすでに作成済み: rg-ymd-dev-001 (japaneast)

# Bicep デプロイ
az deployment group create \
  --resource-group rg-ymd-dev-001 \
  --template-file infra/main.bicep \
  --parameters infra/parameters/dev.bicepparam
```

### Slack App 作成

1. [Slack API サイト](https://api.slack.com/apps) を開く
2. **Create New App** → **From an app manifest** を選択
3. ワークスペースを選択
4. `manifest.yaml` の内容をそのまま貼り付けて作成
5. **Basic Information** → **App-Level Tokens** で `connections:write` スコープのトークンを発行 (`xapp-`)
6. **OAuth & Permissions** → **Install to Workspace** でボットトークンを取得 (`xoxb-`)
7. 取得したトークンを Azure Key Vault に登録（Phase 1b 以降）

---

## 開発ガイド

```bash
# 依存関係インストール
uv sync

# 環境変数設定（開発用）
cp .env.example .env
# .env を編集して SLACK_BOT_TOKEN, SLACK_APP_TOKEN, OPENAI_ENDPOINT, OPENAI_API_KEY を設定

# ローカル起動
uv run python -m bot.main

# テスト実行
uv run pytest

# Lint / Format
uv run ruff check src/
uv run ruff format src/
```

### ディレクトリ構成

```
.
├── pyproject.toml
├── uv.lock
├── Dockerfile
├── manifest.yaml              # Slack App Manifest
├── README.md
├── src/bot/
│   ├── main.py                # Socket Mode エントリポイント
│   ├── config.py              # Key Vault / 環境変数からの設定読み込み
│   ├── logging.py             # 構造化ログ設定
│   ├── slack/                 # Slack イベント・コマンドハンドラ
│   ├── foundry/               # Azure AI Foundry クライアント
│   ├── github/                # GitHub App + GraphQL
│   └── jobs/                  # ACA Jobs エントリポイント
├── tests/
└── infra/
    ├── main.bicep
    ├── modules/
    │   ├── network.bicep
    │   ├── aca.bicep
    │   ├── acr.bicep
    │   ├── keyvault.bicep
    │   ├── foundry.bicep
    │   └── identity.bicep
    └── parameters/
        ├── dev.bicepparam
        └── prod.bicepparam
```

---

## デプロイ

すべてローカルから手動で実行する。

```bash
# イメージビルド & ACR プッシュ（latest + フェーズタグを同時に付ける）
az acr build \
  --registry acrymddev001 \
  --image slack-yamada:latest \
  --image slack-yamada:phase2 .

# ACA のリビジョン更新（--revision-suffix で強制的に新リビジョンを作成）
az containerapp update \
  --name ca-ymd-dev-001 \
  --resource-group rg-ymd-dev-001 \
  --image acrymddev001.azurecr.io/slack-yamada:latest \
  --revision-suffix "v$(date +%s)"
```

---

## 運用

### ログ確認

```bash
az containerapp logs show \
  --name ca-ymd-dev-001 \
  --resource-group rg-ymd-dev-001 \
  --tail 50
```

### リビジョン一覧確認

```bash
az containerapp revision list \
  --name ca-ymd-dev-001 \
  --resource-group rg-ymd-dev-001 \
  -o table
```

### ACR イメージ確認

```bash
az acr repository show-tags \
  --name acrymddev001 \
  --repository slack-yamada \
  -o table
```

### Bot の停止 / 再開

```bash
# 停止（レプリカを 0 に）
az containerapp update \
  --name ca-ymd-dev-001 \
  --resource-group rg-ymd-dev-001 \
  --min-replicas 0

# 再開（レプリカを 1 に）
az containerapp update \
  --name ca-ymd-dev-001 \
  --resource-group rg-ymd-dev-001 \
  --min-replicas 1
```

### ロールバック

```bash
# 特定タグのイメージに戻す
az containerapp update \
  --name ca-ymd-dev-001 \
  --resource-group rg-ymd-dev-001 \
  --image acrymddev001.azurecr.io/slack-yamada:phase2 \
  --revision-suffix "rollback-$(date +%s)"
```

### Key Vault シークレット更新

```bash
az keyvault secret set \
  --vault-name kv-ymd-dev-001 \
  --name "SLACK-BOT-TOKEN" \
  --value "xoxb-新しいトークン"
# 更新後はコンテナを再起動して反映（新リビジョンを作成）
az containerapp update \
  --name ca-ymd-dev-001 \
  --resource-group rg-ymd-dev-001 \
  --image acrymddev001.azurecr.io/slack-yamada:latest \
  --revision-suffix "v$(date +%s)"
```

---

## シークレット管理

本番では全シークレットを Azure Key Vault (`kv-ymd-dev-001`) で管理。Managed Identity 経由でアクセスし、環境変数への直書きは禁止。

| Key Vault シークレット名 | 説明 |
|---|---|
| `SLACK-BOT-TOKEN` | xoxb- トークン |
| `SLACK-APP-TOKEN` | xapp- トークン（Socket Mode 用） |
| `SLACK-SIGNING-SECRET` | 署名検証用 |
| `GITHUB-APP-ID` | GitHub App ID |
| `GITHUB-APP-PRIVATE-KEY` | GitHub App 秘密鍵 |
| `GITHUB-INSTALLATION-ID` | インストール ID |
| `OPENAI-ENDPOINT` | Azure AI Foundry エンドポイント URL |
| `OPENAI-API-KEY` | API キー（Managed Identity 使用時は不要） |

---

## ロードマップ

| フェーズ | 内容 |
|---|---|
| Phase 1a | Resource Group 作成（rg-ymd-dev-001, japaneast） |
| Phase 1b | 基盤インフラ（Bicep: VNet, ACA, ACR, Key Vault） |
| Phase 2 | Slack Socket Mode + Hello World（Key Vault からトークン取得） |
| Phase 3 | OpenAI GPT on Azure AI Foundry 連携（スレッド履歴付きコンテキスト） |
| Phase 4 | GitHub Apps + Projects v2 連携（GraphQL, draft issue, サマリ） |
| Phase 5 | 日次レポート（ACA Jobs, スケジュール実行） |
