import React, { Suspense } from 'react';
import { act, render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { expect, it, vi } from 'vitest';
import { lazyPage, PageLoading } from './lazyPage';

it('loads only the selected page and reuses it on return', async () => {
  let finish!: (page: React.FC) => void;
  const load = vi.fn(() => new Promise<React.FC>((resolve) => { finish = resolve; }));
  const Page = lazyPage(load);
  const view = (selected: boolean) => (
    <Suspense fallback={<PageLoading />}>{selected && <Page />}</Suspense>
  );
  const { rerender } = render(view(false));
  expect(load).not.toHaveBeenCalled();
  rerender(view(true));
  expect(screen.getByRole('status')).toHaveTextContent('画面を読み込んでいます');
  await act(async () => finish(() => <h2>Reader</h2>));
  expect(screen.getByRole('heading', { name: 'Reader' })).toBeVisible();
  expect(screen.queryByRole('status')).not.toBeInTheDocument();
  rerender(view(false));
  rerender(view(true));
  expect(screen.getByRole('heading', { name: 'Reader' })).toBeVisible();
  expect(load).toHaveBeenCalledTimes(1);
});

it('offers recovery without exposing the rejected import or replacing navigation', async () => {
  const Page = lazyPage(async () => { throw new Error('internal module details'); });
  render(
    <>
      <nav aria-label="教材" />
      <Suspense fallback={<PageLoading />}><Page /></Suspense>
    </>,
  );

  const alert = await screen.findByRole('alert');
  expect(alert).toHaveTextContent('画面を読み込めませんでした');
  expect(alert).not.toHaveTextContent('internal module details');
  expect(screen.getByRole('button', { name: '再読み込み' })).toBeEnabled();
  expect(screen.getByRole('navigation', { name: '教材' })).toBeInTheDocument();
});
