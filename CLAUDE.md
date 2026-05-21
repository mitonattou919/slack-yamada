# Slack連携 AI Bot 構築プロジェクト

## 概要
Slackメンションで Claude（on Azure AI Foundry）と対話し、GitHub Projects v2 の操作もできる Bot を作る。Azure Container Apps (ACA) 上で動作する。

## 技術スタック
- 言語: Python 3.12+
- パッケージ管理: uv
- Slack SDK: slack-bolt（Socket Mode、非同期）
- LLM: Azure AI Foundry（Claude モデル、プライベートリンク接続）
- GitHub連携: GitHub Apps + GraphQL（Projects v2 は GraphQL 必須）
- ホスティング: Azure Container Apps
- コンテナレジストリ: Azure Container Registry (ACR)
- シークレット管理: Azure Key Vault（Managed Identity 経由）
- IaC: Bicep
- デプロイ: ローカルから手動（az acr build / az containerapp update）

## 機能要件
1. Slack メンション → Claude on Foundry と対話（スレッド履歴を文脈に含める）
2. Slack 指示 → GitHub Projects v2 に draft issue 登録
3. Slack 指示 → Projects v2 の内容をサマって報告
4. 日次でステータスを Slack にレポート（ACA Jobs 想定）

## アーキテクチャ制約
- Socket Mode なので ingress 不要（コスト・セキュリティ的に有利）
- Key Vault は Managed Identity でアクセス、シークレットは環境変数に直書きしない
- Foundry はプライベートエンドポイント経由、VNet 統合必須
- ログは Azure Monitor / Log Analytics に集約

## 管理するシークレット（Key Vault）
- `SLACK-BOT-TOKEN`（xoxb-）
- `SLACK-APP-TOKEN`（xapp-、Socket Mode 用）
- `SLACK-SIGNING-SECRET`
- `GITHUB-APP-ID`
- `GITHUB-APP-PRIVATE-KEY`
- `GITHUB-INSTALLATION-ID`
- `FOUNDRY-ENDPOINT`
- `FOUNDRY-API-KEY`（Managed Identity で認証できるなら不要）

---

## フェーズ分け（1フェーズずつ確実に進める）

### Phase 1a: ブートストラップ（完了済み）
- Resource Group 作成済み（`rg-ymd-dev-001`、japaneast）

### Phase 1b: 基盤インフラ（完了済み）
- Bicep モジュール構成: VNet (/27), ACA Environment (Consumption, internal: true), Container App, User Assigned Managed Identity, Key Vault (RBAC), ACR (Basic)
- `az deployment group create` でローカルからデプロイ済み
- コンテナ起動確認済み（runningStatus: Running）

### Phase 2: Slack 疎通（Socket Mode + Hello World）
- `slack-bolt` の AsyncApp で Socket Mode 接続
- @メンションされたら "hello world" を返す
- トークンは起動時に Key Vault から取得（`azure-identity` + `azure-keyvault-secrets`）
- `az acr build` + `az containerapp update` でローカルからデプロイ
- 動作確認: 実際の Slack チャンネルでメンション → 応答

### Phase 3: Claude on Foundry 連携
- Foundry 用 Private Endpoint + Private DNS Zone を Bicep に追加
- メンション内容を Claude に投げて応答
- スレッドの過去メッセージを `conversations.replies` で取得して context に含める
- ストリーミング応答も検討（Slack 側は `chat.update` で逐次更新）
- 動作確認: プライベート IP で Foundry に到達できること、対話が成立すること

### Phase 4: GitHub Apps 連携（Projects v2）
- GitHub App 作成・インストール手順を README に記載
- JWT → Installation Token のフロー実装（トークンキャッシュ込み）
- GraphQL で Projects v2 操作:
  - `addProjectV2DraftIssue` mutation で draft issue 登録
  - Projects v2 の items 取得 → サマリ生成
- Slack の slash command or 特定キーワードでトリガー

### Phase 5: 日次レポート
- ACA Jobs（スケジュールジョブ）で実装
- 同じコードベースで entrypoint だけ切り替え
- Projects v2 の状況を集計 → Slack の指定チャンネルに投稿

---

## Slack App Manifest
最初に Slack App Manifest (YAML) も作成してほしい。`manifest.yaml` としてリポジトリに含め、README に「これを Slack App 作成画面に貼り付けて」と書いとく。

含めるもの:
- Bot User 設定
- Socket Mode 有効化
- 必要なスコープ:
  - `app_mentions:read`
  - `chat:write`
  - `channels:history`（スレッド読むため）
  - `groups:history`（プライベートチャンネル対応するなら）
  - `im:history`（DM 対応するなら）
  - `reactions:write`（処理中リアクション付けるなら）
- Event Subscriptions:
  - `app_mention`
- Slash Commands（GitHub 操作用、例: `/gh-summary`, `/gh-draft`）

---

## デプロイ手順

すべてローカルから手動実行。

```bash
# インフラ
az deployment group create \
  --resource-group rg-ymd-dev-001 \
  --template-file infra/main.bicep \
  --parameters infra/parameters/dev.bicepparam

# イメージビルド & ACR プッシュ
az acr build --registry acrymddev001 --image slack-yamada:latest .

# ACA 更新
az containerapp update \
  --name ca-ymd-dev-001 \
  --resource-group rg-ymd-dev-001 \
  --image acrymddev001.azurecr.io/slack-yamada:latest
```

### 認証
- ACR への push: `az login` 済みユーザーに `AcrPush` ロール
- ACA からの pull: Managed Identity に `AcrPull` ロール（トークン不要）

---

## ディレクトリ構成（提案）

```
.
├── pyproject.toml
├── uv.lock
├── Dockerfile
├── manifest.yaml              # Slack App Manifest
├── README.md
├── src/
│   └── bot/
│       ├── __init__.py
│       ├── main.py            # Socket Mode エントリポイント
│       ├── jobs/
│       │   └── daily_report.py  # ACA Jobs エントリポイント
│       ├── slack/             # Slack handler 群
│       ├── foundry/           # Foundry クライアント
│       ├── github/            # GitHub App + GraphQL
│       ├── config.py          # Key Vault からの設定読み込み
│       └── logging.py         # 構造化ログ設定
├── tests/
├── infra/
│   ├── main.bicep
│   ├── modules/
│   │   ├── network.bicep
│   │   ├── aca.bicep
│   │   ├── keyvault.bicep
│   │   ├── foundry.bicep
│   │   └── identity.bicep
│   └── parameters/
│       ├── dev.bicepparam
│       └── prod.bicepparam
```

---

## 進め方のお願い

- **まず Phase 1b の Bicep モジュール構成から提案して**
- 各フェーズ完了時に**動作確認手順**もセットで出して
- **ハマりどころは先に警告**してほしい。特に:
  - Foundry プライベートリンクの Private DNS Zone 設定（A レコード自動登録されんケース）
  - ACA の VNet 統合と Subnet 要件（/27 以上、委任設定）
  - Socket Mode の再接続・例外処理（コネクション切れたら自動復帰）
  - GitHub App の JWT 有効期限（10 分）と Installation Token のキャッシュ
  - Projects v2 の Node ID 取得方法（org/user で API が違う）
  - ACR の Managed Identity pull 設定（ACA の registry credentials に system/user assigned identity を指定）

- コードは型ヒント・async/await ベース、ロガーは構造化ログ（structlog or 標準 logging）
- テストは pytest、Slack / GitHub / Foundry はモック化前提で設計
- **質問があれば随時聞いて**。勝手に決めずに確認してほしい

## 最初にやってほしいこと
1. リソース命名規則（prefix、env サフィックス等）とリージョンを確認
2. Phase 1b の Bicep モジュール構成へ進む