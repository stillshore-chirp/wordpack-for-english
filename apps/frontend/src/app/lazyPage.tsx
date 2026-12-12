import React from 'react';
import { Button, EmptyState } from '../shared/ui';

export const PageLoading = () => (
  <EmptyState role="status">画面を読み込んでいます…</EmptyState>
);

const PageLoadFailure = () => (
  <EmptyState role="alert">
    <p>画面を読み込めませんでした。接続を確認して、ページを再読み込みしてください。</p>
    <Button variant="primary" onClick={() => window.location.reload()}>
      再読み込み
    </Button>
  </EmptyState>
);

// 配信の切り替えで古いファイルを取得できない場合も、メニューとログアウトは残す。
// ページの描画や API の例外はここで捕捉せず、モジュールの読み込み失敗だけを扱う。
export const lazyPage = <Props extends object>(
  load: () => Promise<React.ComponentType<Props>>,
) => React.lazy<React.ComponentType<Props>>(async () => {
  try {
    return { default: await load() };
  } catch {
    return { default: PageLoadFailure };
  }
});
