# バックエンド性能回帰チェック（p95）

## 目的
主要エンドポイントの p95 応答時間を定期的に計測し、回帰を早期検知します。

## 対象
- `/healthz`
- `/api/word/pack`
- `/api/word/packs?limit=50`（合成した 500 件から 50 件を表示）

各経路を 3 回ウォームアップし、20 回の応答時間を昇順に並べた 19 番目を p95 とします。
一覧は計測前に総数とページ件数も照合します。同期読み取りがイベントループを占有しないことは
時間の閾値に頼らず別のテストで確認します。

### 一覧の性能を比較するとき

- 定期検査は FastAPI の TestClient とインメモリのフェイクを使います。本番の回線遅延や Firestore の料金は測れません。
- 実 SDK での確認は [Firestore Emulator の手順](index.md) に従い、外部データを含まないローカル環境で行います。
  `tests/integration/test_api_firestore_emulator.py` が所有者の絞り込みと公開フラグの取得を確認します。
- フィールド量と文書数を区別します。本文を大きくした場合も一覧のスナップショットに
  `data_core` と所有者情報が含まれないことを `tests/backend/test_firestore_store.py` で確認します。
  件数・候補数・最近の項目には認可範囲の全件を使うため、読み取る文書数は減りません。

## 実行方法（ローカル）
1. 必要に応じて `.env` やテスト用の環境変数を設定します。
2. `pytest` を実行して p95 を確認します。

### 正例（推奨）
```bash
API_P95_THRESHOLD_MS=1500 PYTHONPATH=apps/backend pytest -q --no-cov tests/test_api_performance.py
```

### 負例（閾値が厳しすぎて回帰でなくても落ちる）
```bash
API_P95_THRESHOLD_MS=10 PYTHONPATH=apps/backend pytest -q --no-cov tests/test_api_performance.py
```

## CI 運用
- 週次での回帰検知は [`scheduled-maintenance.yml`](../../.github/workflows/scheduled-maintenance.yml) の `schedule`（全suite）で実行します。手動実行は GitHub Actions の `workflow_dispatch` で `suite=backend-performance` を選択します。
- ステージング/本番前の実行時は `API_P95_THRESHOLD_MS` を環境に合わせて調整してください。

## 環境変数
- `API_P95_THRESHOLD_MS`: p95 の許容値（ミリ秒）。未設定時はテスト内で既定値を使用します。
