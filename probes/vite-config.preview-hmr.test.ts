import { expect, it, onTestFinished, vi } from 'vitest';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createServer, preview } from 'vite';
import type { ConfigEnv, UserConfig } from 'vite';
import viteConfig from '../vite.config';

// Keep preview and its lazy dev server real. Observe only the configuration
// that the harness passes to createServer.
vi.mock('vite', async (importOriginal) => {
  const vite = await importOriginal<typeof import('vite')>();
  return { ...vite, createServer: vi.fn(vite.createServer) };
});

it.each([true, false])(
  'binds harness HMR only in E2E preview (enabled: %s)',
  async (enabled) => {
    const start = vi.mocked(createServer);
    start.mockClear();
    vi.stubEnv('WEB_SHELL_E2E_USE_PREVIEW', enabled ? '1' : undefined);
    onTestFinished(() => vi.unstubAllEnvs());
    const dist = await mkdtemp(join(tmpdir(), 'preview-hmr-'));
    onTestFinished(() => rm(dist, { recursive: true, force: true }));
    const html = '<!doctype html><title>Preview</title>';
    await writeFile(join(dist, 'index.html'), html);
    const config = viteConfig as (env: ConfigEnv) => UserConfig;
    const server = await preview({
      ...config({
        command: 'serve',
        mode: 'test',
        isSsrBuild: false,
        isPreview: true,
      }),
      configFile: false,
      build: { outDir: dist },
      preview: { host: '127.0.0.1', port: 0 },
    });
    onTestFinished(() => server.close());
    const origin = server.resolvedUrls!.local[0];
    const page = await fetch(origin);
    expect(page.status).toBe(200);
    expect(await page.text()).toBe(html);
    expect(start).not.toHaveBeenCalled();

    const response = await fetch(
      new URL('/e2e/host-directory-picker-harness.html', origin),
    );
    const body = await response.text();
    if (!enabled) {
      expect(body).not.toContain('/@vite/client');
      expect(start).not.toHaveBeenCalled();
      return;
    }
    expect(response.status).toBe(200);
    expect(body).toContain('/@vite/client');
    expect(start).toHaveBeenCalledTimes(1);
    const hmr = start.mock.calls[0][0]?.server?.hmr;
    const sameServer =
      typeof hmr === 'object' && hmr.server === server.httpServer;
    expect(sameServer, 'HMR must share the preview HTTP server').toBe(true);
  },
);
