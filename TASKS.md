# Tasks

## Phase 1a: ブートストラップ
- [x] Resource Group 作成（rg-ymd-dev-001, japaneast）

## Phase 1b: 基盤インフラ
- [x] Bicep モジュール作成（network, identity, keyvault, acr, aca）
- [x] `az deployment group create` でデプロイ
- [x] コンテナ起動確認（runningStatus: Running）

## Phase 2: Slack 疎通
- [x] `azure-identity` + `azure-keyvault-secrets` 追加
- [x] Key Vault からトークン取得する config 実装
- [x] `slack-bolt` AsyncApp に移行
- [x] ACR にイメージをビルド & プッシュ
- [x] ACA にデプロイして実際の Slack チャンネルで動作確認

## Phase 3: OpenAI GPT on Foundry 連携
- [ ] Foundry Private Endpoint + Private DNS Zone を Bicep に追加
- [ ] メンション内容を OpenAI GPT に投げて応答
- [ ] スレッド履歴を context に含める

## Phase 4: GitHub Apps + Projects v2 連携
- [ ] GitHub App 作成・Key Vault にシークレット登録
- [ ] JWT → Installation Token フロー実装
- [ ] `/gh-draft` slash command 実装
- [ ] `/gh-summary` slash command 実装

## Phase 5: 日次レポート
- [ ] ACA Jobs で日次レポートジョブ実装
- [ ] Projects v2 集計 → Slack 投稿
