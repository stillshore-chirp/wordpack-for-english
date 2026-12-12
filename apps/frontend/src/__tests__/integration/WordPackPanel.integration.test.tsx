import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import '@testing-library/jest-dom';
import { App } from '../../App';
import { AppProviders } from '../../main';

const isIntegrationTest = process.env.INTEGRATION_TEST === 'true';
const describeIfIntegration = isIntegrationTest ? describe : describe.skip;
const integrationBackendOrigin = process.env.BACKEND_PROXY_TARGET || 'http://127.0.0.1:8000';
const INTEGRATION_TIMEOUT_MS = 180000;

/**
 * 実HTTP を通すため、相対パスの fetch をバックエンド起点に変換する。
 * なぜ: Vitest 環境では /api/... がテストランナー自身に向いてしまうため。
 */
const installIntegrationFetch = (origin: string): (() => void) => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === 'string' ? input : input.toString();
    if (url.startsWith('/')) {
      return originalFetch(new URL(url, origin).toString(), init);
    }
    return originalFetch(input, init);
  };
  return () => {
    globalThis.fetch = originalFetch;
  };
};

const renderApp = () =>
  render(
    <AppProviders googleClientId="">
      <App />
    </AppProviders>,
  );

const generateUniqueLemma = () => `integration-${Date.now()}`;

/**
 * バックエンドが起動している前提で WordPack 生成フローを確認する統合テスト。
 * なぜ: fetch -> API -> UI 反映までの連携をローカルで保証するため。
 */
describeIfIntegration('WordPackPanel integration (real backend)', () => {
  let uninstallFetch: (() => void) | null = null;

  beforeAll(() => {
    uninstallFetch = installIntegrationFetch(integrationBackendOrigin);
  });

  afterAll(() => {
    uninstallFetch?.();
    uninstallFetch = null;
  });

  it(
    '辞書を読み込み、生成キューから作成した単語の概要を開ける',
    async () => {
      renderApp();

      const lemmaInput = await screen.findByLabelText('見出し語', {}, { timeout: INTEGRATION_TIMEOUT_MS });
      const generateButton = await screen.findByRole('button', { name: '作成を開始' }, { timeout: INTEGRATION_TIMEOUT_MS });
      const lemma = generateUniqueLemma();

      await userEvent.clear(lemmaInput);
      await userEvent.type(lemmaInput, lemma);
      await userEvent.click(generateButton);

      await screen.findByText('WordPack を生成しました', {}, { timeout: INTEGRATION_TIMEOUT_MS });
      const queue = screen.getByRole('region', { name: '生成キュー' });
      const open = await within(queue).findByRole('button', {
        name: `${lemma} の生成結果プレビューを開く`,
      }, { timeout: INTEGRATION_TIMEOUT_MS });
      await userEvent.click(open);
      const preview = await screen.findByRole('dialog', { name: `WordPack プレビュー: ${lemma}` });
      expect(await within(preview).findByRole('heading', { name: '概要' }, {
        timeout: INTEGRATION_TIMEOUT_MS,
      })).toBeInTheDocument();
      expect(preview).toHaveTextContent(lemma);
    },
    INTEGRATION_TIMEOUT_MS,
  );
});
