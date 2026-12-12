# フロントエンド統合テスト（実バックエンド接続）

## 目的
- 辞書画面を読み込み、「作成を開始」から実 HTTP で単語を生成した後、生成キューから該当するプレビューを開いて概要を確認する。
- MSW モックでは検知できない「バックエンド起動・実データ連携」の回帰を早期に捕捉する。

## 前提（バックエンド起動）
1. Firestore エミュレータを起動する（例: `make firestore-emulator`）。
2. バックエンドをローカル起動する（例: `DISABLE_SESSION_AUTH=true python -m uvicorn backend.main:app --app-dir apps/backend`）。
   - `DISABLE_SESSION_AUTH=true` はループバックで起動した隔離テスト専用です。認証・認可は別途バックエンドの契約テストで確認してください。
   - 外部サービスを使わずに検証するには `LLM_PROVIDER=local` と `EMBEDDING_PROVIDER=local` を設定します。
   - Firestore への書き込みに必要な `FIRESTORE_PROJECT_ID` / `FIRESTORE_EMULATOR_HOST` を `.env` または環境変数で設定してください。

## テスト実行
- **正例（推奨）**:
  ```bash
  # backend を 127.0.0.1:8000 で起動している場合
  cd apps/frontend
  INTEGRATION_TEST=true BACKEND_PROXY_TARGET=http://127.0.0.1:8000 npm run test
  ```
- **負例（NG: 統合テストがスキップされる）**:
  ```bash
  # INTEGRATION_TEST が未設定のまま実行すると統合テストは skip されます
  cd apps/frontend
  npm run test
  ```

## 補足
- `INTEGRATION_TEST=true` のときは `vitest.setup.ts` で MSW を無効化し、実HTTP通信に切り替えています。
- `BACKEND_PROXY_TARGET` はバックエンドの起動先オリジンを指定します（既定: `http://127.0.0.1:8000`）。
