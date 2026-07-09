# tsurugi-or

Tsurugi UDTF 経由で Google OR-Tools を利用する組合せ最適化サービス。AI チャット UI と可視化ウィジェット付き。

[English](README.md)

FastAPI + Vue/Quasar + Tsurugi + LangGraph。ブラウザ上でスケジューリング・配送ルート・3D 箱詰めのデモを試せます。**LLM は任意** — API キーがなくても DB・手動求解・ウィジェットは利用できます。

![画面イメージ](docs/images/tsurugi-or.png)

## クイックスタート

```bash
cp .env.example .env
docker compose up --build
```

http://localhost:8080/ を開く。

AI チャットを使う場合は `.env` に `OPENAI_API_KEY` を設定してください。

## 主な機能

- 製造ラインスケジュール（ジョブショップ）デモ
- 基本 VRP（配送ルート）デモ
- 3D コンテナ箱詰めデモ
- AI チャット（LLM 設定時）
- 表形式入力と結果ウィジェット（タイムライン・地図・表・3D）
- tgsql からの `APPLY Solve(...)` 直接実行

## 動作要件

- [Docker](https://docs.docker.com/get-docker/) と Docker Compose v2
- AI（任意）: `OPENAI_API_KEY` またはホスト上の Ollama
- データベース: [Tsurugi](https://github.com/project-tsurugi/tsurugidb)（compose に同梱）

初回起動時にデモデータが自動投入されます。

## ドキュメント

| 文書 | 内容 |
|------|------|
| [docs/user-manual.md](docs/user-manual.md) | 利用者向け操作ガイド |
| [BUILD.md](BUILD.md) | ビルド・環境変数・プラグイン再ビルド |
| [docs/release-notes.md](docs/release-notes.md) | リリース履歴 |
| [udtf/README.md](udtf/README.md) | Solve UDTF の引数・出力列 |

## ライセンス

Apache License 2.0 — [LICENSE](LICENSE) を参照。

## セキュリティ

[SECURITY.md](SECURITY.md) を参照。

## コントリビューション

本リポジトリは公開ミラーです。[CONTRIBUTING.md](CONTRIBUTING.md) を参照。
