# 利用者マニュアル

| 項目 | 内容 |
|------|------|
| 版番号 | 1.1 |
| 作成日 | 2026-07-07 |
| 対象システム | tsurugi-or |
| 対象読者 | Web UI で最適化問題を試す利用者（企画・業務・検証担当など） |

## 変更履歴

| 版 | 日付 | 変更内容 |
|----|------|----------|
| 1.0 | 2026-07-07 | 初版作成 |
| 1.1 | 2026-07-08 | tgsql で Solve を呼び出す手順・サンプルを追記 |


---

## 1. はじめに

### 1.1 このシステムでできること

tsurugi-or は、組合せ最適化（Google OR-Tools）をブラウザ上のチャットと可視化ウィジェットで試すための PoC です。次のようなことができます。

- 製造ラインの工程スケジュール、配送ルート、コンテナへの箱詰めなど、同梱デモを実行する
- AI チャットで課題の説明や入力データの整理を行う（LLM 設定時）
- 入力データを表形式で確認・編集し、求解結果をタイムライン・地図・表・3D 表示で見る
- 端末の **tgsql** から SQL の `APPLY Solve(...)` で求解を直接試す（検証・比較用途）

### 1.2 前提

- 運用者がシステムを起動済みであること（通常は http://localhost:8080）
- LLM を使う場合は運用者が API キー等を設定していること。未設定でもデモの手動求解は利用可能

### 1.3 PoC の制限

次の機能は含まれません。

- ユーザー認証・権限管理
- セッションやデータの物理削除 UI（運用者向け操作が必要な場合あり）
- ガントチャート上でのドラッグ編集
- 本番 SLA を想定した性能保証

---

## 2. 画面構成

### 2.1 全体レイアウト

```
┌─────────────────────────────────────────────────────────┐
│ ヘッダ（tsurugi-or）  [クイックフィルタ] [サーバーログ]   │
├──────────┬──────────────────────────────────────────────┤
│          │                                              │
│ セッション │           チャット（中央）                    │
│ ナビ      │     ・メッセージ履歴                          │
│          │     ・課題プレビュー / 求解結果ウィジェット      │
│          │                                              │
├──────────┴──────────────────────────────────────────────┤
│ サーバーログ（開いたときのみ、画面下部）                    │
└─────────────────────────────────────────────────────────┘
```

### 2.2 ヘッダ

| 要素 | 説明 |
|------|------|
| タイトル「tsurugi-or」 | クリックでトップ（セッション未選択状態）へ移動 |
| ヘッダの色 | 青: バックエンドに接続できている。赤 + 「サーバに接続できません」: 接続不可（運用者に連絡） |
| クイックフィルタ | 左のセッション一覧パネルの表示／非表示 |
| サーバーログ | 下部ログパネルの表示／非表示 |

### 2.3 セッションナビ（左パネル）

- **新規セッション**: タイトルと問題スキーマを選んでセッションを作成
- **デモセッション**: あらかじめ入力データが入ったサンプル（すぐ試せる）
- **セッション一覧**: 作成済みセッションへの切り替え

セッションを選ぶと、中央のチャットがそのセッションの履歴を表示します。

### 2.4 チャット（中央）

| 領域 | 説明 |
|------|------|
| ツールバー | LLM のプロバイダ・モデル選択（設定されている場合） |
| メッセージ一覧 | ユーザー発言、アシスタント応答、課題プレビュー、求解結果ウィジェット |
| 入力欄 | メッセージ入力。「送信」または Ctrl+Enter で送信 |

---

## 3. セッションの使い方

### 3.1 デモセッションで試す（推奨）

初めて使う場合は、左パネルの「デモセッション」から次のいずれかを開いてください。

| デモ | 問題スキーマ | 内容 |
|------|--------------|------|
| 製造ラインスケジュール計画デモ | `scheduling.interval_job_shop` | ジョブショップ型の工程スケジュール |
| 製造ラインスケジュール計画（固定あり）デモ | `scheduling.interval_job_shop_reschedule` | 固定工程・無効区間付き再スケジュール |
| 車両配送経路 デモ | `routing.basic_vrp` | 倉庫からの配送ルート最適化 |
| コンテナ箱詰め | `packing.container_3d` | 3D コンテナへの箱配置 |

デモを開いたら、チャット内の「課題プレビュー」でデータを確認し、「求解」ボタンで最適化を実行します。

### 3.2 新規セッションを作る

1. 左パネルで「新規セッション」をクリック
2. タイトル（任意）と「問題スキーマ」を選択
3. 「作成」をクリック

作成後、チャットで課題を説明するか、課題プレビューが表示されたら入力データを登録します。

---

## 4. 課題プレビューと入力データ

チャットに「課題プレビュー」ブロックが表示されると、現在のセッション向け入力データを確認・編集できます。

### 4.1 入力テーブル

問題スキーマごとに、論理テーブル（例: タスク、工程、地点、コンテナ、箱種）が並びます。各テーブルは展開すると次が見られます。

- 行数の概要
- 列の意味（列名・表示名・型・説明）
- データ行（最大 10 行ずつページ表示）

### 4.2 データの登録方法

| 操作 | 説明 |
|------|------|
| 行を追加 | フォームで 1 行ずつ追加 |
| 行の編集 | 各行の編集アイコンから修正 |
| CSV アップロード | テーブル単位で CSV を一括取り込み |
| テンプレート DL | そのテーブル用の CSV テンプレートをダウンロード |

CSV の列はスキーマ定義に従ってください。テンプレートを利用すると形式ミスを防げます。

### 4.3 求解済みのプレビュー

一度求解した課題プレビューは、求解時点の入力データのスナップショットとして表示されます（編集不可）。別条件で求解し直す場合は、チャットで入力を更新し、新しい課題プレビューを生成してください。

---

## 5. 求解の実行

### 5.1 手動求解

課題プレビュー下部の「求解」ボタンを押すと、登録済み入力に対して最適化が実行されます。

- 求解中はボタンにローディング表示があります
- 完了するとチャットに結果メッセージとウィジェットが追加されます
- 求解にかかった時間などのメタ情報が表示されることがあります

求解後、同じプレビューの「求解」ボタンは無効になります（「求解済み」表示）。

### 5.2 AI チャット経由

LLM が設定されている場合、自然言語で次のような指示ができます。

- 課題の説明と入力データの整理
- 問題スキーマ・ソルバーの選定
- `set_input` による入力の更新
- `solve` による求解と結果の説明

プロバイダ・モデルはチャット上部のプルダウンで切り替えられます。

### 5.3 求解時間について

既定の求解タイムアウトは約 30 秒です。箱数が多い 3D 箱詰めなどは、タイムアウト内に「実行可能解（FEASIBLE）」が返るとは限りません。入力規模を小さくするか、運用者にタイムアウト延長を依頼してください。

### 5.4 tgsql からの求解

端末で SQL を直接実行する手順とサンプルは [§11 tgsql で Solve を呼び出す](#11-tgsql-で-solve-を呼び出す) を参照してください。

---

## 6. 結果ウィジェット

求解が成功すると、問題の種類（`solution_type`）に応じたウィジェットがチャットに表示されます。

### 6.1 タイムライン（`timeline`）

**対象**: 製造ラインスケジュール系デモ

| 操作 | 説明 |
|------|------|
| 表示 | リソース（機械・ライン）ごとに横軸時間のバーで工程を表示 |
| 色 | タスク ID ごとに色分け。固定工程・無効区間は別スタイル |
| クリック | 工程バーをクリックすると同じタスク ID の工程がハイライト |
| ツールチップ | タスク ID、工程順序、所要時間 |

### 6.2 ルート 2D（`route_2d`）

**対象**: 車両配送経路 デモ

| 操作 | 説明 |
|------|------|
| 表示 | 地点を地図上の点、車両ルートを線で表示 |
| 色 | 車両ごとに色分け |
| 倉庫 | デポ（出発点）を区別して表示 |

### 6.3 表（`table`）

**対象**: 表形式で十分な結果

求解結果の行がテーブルとして表示されます。列は問題スキーマの出力定義に従います。

### 6.4 3D 箱詰め（`packing_3d`）

**対象**: コンテナ箱詰めデモ

| 操作 | 説明 |
|------|------|
| ドラッグ | マウスドラッグで視点（カメラ）を回転 |
| ホイール | ズームイン／アウト |
| ホバー | 箱にマウスを乗せると箱 ID・サイズ（W×H×D）をツールチップ表示 |
| 色 | 箱種（`type_id`）ごとに色分け。辺は濃い色、面はやや明るい半透明 |

画面下部に次の指標が表示される場合があります。

- **手前の空き深さ**: コンテナ手前方向の未使用深さ
- **使用奥行**: 配置に使った奥行の最大値
- **体積率**: 箱の体積合計に対するコンテナ体積の割合（%）

---

## 7. 問題スキーマ（プリセット）一覧

利用者が選べる主な問題スキーマは次のとおりです。

| 表示名 | ID | 主な入力 | 結果表示 |
|--------|-----|----------|----------|
| 製造ラインスケジュール計画デモ | `scheduling.interval_job_shop` | タスク、工程、固定無効区間など | タイムライン |
| 製造ラインスケジュール計画（固定あり）デモ | `scheduling.interval_job_shop_reschedule` | 上記 + 固定工程割当 | タイムライン |
| 基本 VRP | `routing.basic_vrp` | 地点、車両 | ルート 2D |
| コンテナ箱詰め（3D）デモ | `packing.container_3d` | コンテナ、箱種 | 3D 箱詰め |

各スキーマの列定義の詳細は、課題プレビュー内の「列の意味」を参照してください。

---

## 8. チャットのヒント

### 8.1 うまく使うコツ

- まずデモセッションで求解まで一通り試し、ウィジェットの見方に慣れる
- 新規セッションでは、目的（何を最小化／満たしたいか）と制約を短く書いてから入力を登録する
- CSV テンプレートで入力を作り、アップロードすると大量データの登録が容易

### 8.2 LLM が使えない場合

API キー未設定やネットワーク障害でチャットの AI 応答が得られないことがあります。その場合でも次は利用できます。

- デモセッションの閲覧
- 課題プレビューでの手動入力行追加・CSV アップロード
- 「求解」ボタンによる手動求解とウィジェット表示

ヘッダが赤い場合はバックエンド自体に接続できていないため、運用者に連絡してください。

---

## 9. よくある質問

### Q. 求解ボタンが押せない

- 問題スキーマが未設定のセッションでは求解できません
- すでに求解済みの課題プレビューでは再求解できません。新しいプレビューを生成してください

### Q. 求解は成功したがウィジェットが空に見える

- 入力データが空、または制約を満たす解がない場合があります。入力行数と課題プレビューの内容を確認してください

### Q. 3D 表示で箱の色がすべて灰色

- 表示上の不具合の可能性があります。ブラウザを再読み込みし、それでも続く場合は運用者に連絡してください

### Q. 別の PC からアクセスしたい

- 運用者がファイアウォールと CORS 設定を変更する必要があります（PoC 既定は localhost のみ）

### Q. データを消したい

- PoC では UI からセッション削除が提供されていない場合があります。運用者にデータ初期化を依頼してください

---

## 10. 用語（簡易）

| 用語 | 意味 |
|------|------|
| セッション | 1 つの最適化課題をまとめた単位。入力データとチャット履歴が紐づく |
| 問題スキーマ | 入力テーブル構造・ソルバー・結果の形式を定義したプリセット |
| 課題プレビュー | 求解前に入力データを確認・編集する UI ブロック |
| 求解 | OR-Tools による最適化の実行 |
| solution_type | 結果ウィジェットの種類（`timeline`, `route_2d`, `table`, `packing_3d`） |
| UDTF / Solve | Tsurugi 上の表値関数。SQL の `APPLY Solve(...)` で OR-Tools 求解を呼び出す |
| tgsql | Tsurugi に接続して SQL を実行する CLI |

---

## 11. tgsql で Solve を呼び出す

Web UI 以外に、Tsurugi 付属の **tgsql** から SQL で求解を直接実行できます。REST API やチャットの「求解」と同じ `APPLY Solve` 経路を通るため、結果の比較や自動検証に使えます。

### 11.1 前提

| 項目 | 内容 |
|------|------|
| システム起動 | Docker Compose またはネイティブ環境で Tsurugi・UDTF が起動していること |
| UDTF プラグイン | 初回起動時に `plugin-builder` によるビルドが完了していること（`BUILD.md` 参照） |
| 入力データ | 対象 `session_id` に入力データが登録されていること（デモセッションは `db-init` 時に投入済み） |
| tgsql | Tsurugi コンテナ内に同梱。ホストに tgsql を入れている場合はそちらからも可 |

### 11.2 接続と実行の基本

**Docker Compose 利用時（コンテナ内で実行）**

```bash
# 例: 同梱 SQL をコンテナにコピーして実行
docker compose cp db/examples/solve_job_shop.sql tsurugi:/tmp/solve_job_shop.sql
docker compose exec tsurugi tgsql -c tcp://localhost:12345 --script /tmp/solve_job_shop.sql
```

**ホストから tgsql がある場合**

```bash
tgsql -c tcp://localhost:12345 --script db/examples/solve_job_shop.sql
```

対話的に 1 文だけ実行する例:

```bash
docker compose exec -it tsurugi tgsql -c tcp://localhost:12345
```

### 11.3 SQL の書き方

`Solve` は **4 引数**の UDTF です。`FROM (SELECT ... ) AS p APPLY Solve(...) AS r` の形で呼び出します。

| 引数 | 型（SQL） | 説明 |
|------|-----------|------|
| `session_id` | 文字列 | 求解対象セッション ID（例: `demo-sched-001`） |
| `problem_schema` | 文字列 | 問題スキーマ ID（例: `scheduling.interval_job_shop`） |
| `solver` | 文字列 | ソルバー名。省略相当はスキーマのデフォルト（例: `cp_sat`, `routing`） |
| `max_time_seconds` | **INT** | 求解の時間上限（秒） |

**重要**: 第 4 引数 `max_time_seconds` は proto 上 `int32`（Tsurugi では INT4）です。整数リテラル `30` だけを渡すと BIGINT 扱いになり **`table-valued function not declared`** となることがあります。必ず **`CAST(30 AS INT)`** を使ってください。

共通の骨格:

```sql
SELECT r.<必要な列>
FROM (
  SELECT '<session_id>' AS session_id,
         '<problem_schema_id>' AS problem_schema,
         '<solver>' AS solver,
         CAST(30 AS INT) AS max_time_seconds
) AS p
APPLY Solve(p.session_id, p.problem_schema, p.solver, p.max_time_seconds) AS r;
```

各行には `run_id`, `status`, `objective_value` などの共通列に加え、問題種別ごとの列が含まれます。使わない列は 0 または空に相当する値になります。

### 11.4 デモセッション別サンプル

いずれもリポジトリの `db/examples/` にある SQL と同等、またはその拡張です。実行前に対応するデモの入力データが Tsurugi に存在している必要があります。

#### 製造ラインスケジュール（`demo-sched-001`）

ファイル: [db/examples/solve_job_shop.sql](../db/examples/solve_job_shop.sql)

```sql
SELECT r.task_id, r.sequence, r.resource_id, r.start_time, r.end_time,
       r.status, r.objective_value
FROM (
  SELECT 'demo-sched-001' AS session_id,
         'scheduling.interval_job_shop' AS problem_schema,
         'cp_sat' AS solver,
         CAST(30 AS INT) AS max_time_seconds
) AS p
APPLY Solve(p.session_id, p.problem_schema, p.solver, p.max_time_seconds) AS r;
```

#### 製造ライン（固定あり）（`demo-sched-002`）

```sql
SELECT r.task_id, r.sequence, r.resource_id, r.start_time, r.end_time,
       r.status, r.objective_value
FROM (
  SELECT 'demo-sched-002' AS session_id,
         'scheduling.interval_job_shop_reschedule' AS problem_schema,
         'cp_sat' AS solver,
         CAST(30 AS INT) AS max_time_seconds
) AS p
APPLY Solve(p.session_id, p.problem_schema, p.solver, p.max_time_seconds) AS r;
```

#### 車両配送経路（`demo-vrp-001`）

ファイル: [db/examples/solve_vrp.sql](../db/examples/solve_vrp.sql)

```sql
SELECT r.vehicle_id, r.stop_sequence, r.node_id, r.cumulative_distance,
       r.status, r.objective_value
FROM (
  SELECT 'demo-vrp-001' AS session_id,
         'routing.basic_vrp' AS problem_schema,
         'routing' AS solver,
         CAST(30 AS INT) AS max_time_seconds
) AS p
APPLY Solve(p.session_id, p.problem_schema, p.solver, p.max_time_seconds) AS r;
```

#### コンテナ箱詰め（`demo-pack-001`）

箱数が多いと 30 秒以内に完了しないことがあります。必要に応じて `CAST(60 AS INT)` などに延長してください。

```sql
SELECT r.box_id, r.type_id, r.x, r.y, r.z,
       r.box_width, r.box_height, r.box_depth,
       r.status, r.objective_value
FROM (
  SELECT 'demo-pack-001' AS session_id,
         'packing.container_3d' AS problem_schema,
         'cp_sat' AS solver,
         CAST(30 AS INT) AS max_time_seconds
) AS p
APPLY Solve(p.session_id, p.problem_schema, p.solver, p.max_time_seconds) AS r;
```

### 11.5 結果の見方

| 列 | 説明 |
|----|------|
| `run_id` | 求解実行ごとの ID |
| `status` | `OPTIMAL`, `FEASIBLE`, `INFEASIBLE` など |
| `objective_value` | 目的関数値（各行に同値が入る） |
| `row_index` | 結果行の通し番号 |

問題種別ごとの主な列:

| 問題スキーマ | 主な結果列 |
|--------------|------------|
| `scheduling.interval_job_shop` 系 | `task_id`, `sequence`, `resource_id`, `start_time`, `end_time` |
| `routing.basic_vrp` | `vehicle_id`, `stop_sequence`, `node_id`, `cumulative_distance` |
| `packing.container_3d` | `box_id`, `type_id`, `x`, `y`, `z`, `box_width`, `box_height`, `box_depth` |

Web UI で求解した場合の `objective_value` と、tgsql の結果は同一経路のため一致します（許容誤差内）。

### 11.6 よくあるエラー

| メッセージ | 原因と対処 |
|------------|------------|
| `table-valued function not declared` | `max_time_seconds` に `CAST(... AS INT)` していない、または UDTF プラグイン未登録 |
| 結果が 0 行 | `session_id` に入力データがない、または `INFEASIBLE` |
| `Unknown problem_schema_id` | UDTF サーバーが古いイメージのまま。運用者に `udtf` の再ビルドを依頼 |
| 接続できない | Tsurugi 未起動。`tcp://localhost:12345` の到達性を確認 |

詳細は [BUILD.md](../BUILD.md) および [udtf/README.md](../udtf/README.md) を参照してください。

---

## 付録: 操作の流れ（デモの例）

**製造ラインスケジュール**

1. 左パネル「製造ラインスケジュール計画デモ」をクリック
2. チャット内の課題プレビューでタスク・工程を確認
3. 「求解」をクリック
4. タイムラインウィジェットで工程配置を確認。バーをクリックしてタスク単位で追跡

**コンテナ箱詰め**

1. 左パネル「コンテナ箱詰め」をクリック
2. 課題プレビューでコンテナ寸法と箱種を確認
3. 「求解」をクリック（箱数が多いと数十秒かかることがある）
4. 3D ウィジェットをドラッグ・ズームして配置を確認。体積率などの指標を参照
