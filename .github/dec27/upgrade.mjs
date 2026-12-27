// Run from the built Qwen packages/web-shell directory with Playwright installed.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { join, dirname } from 'node:path';
import { pathToFileURL } from 'node:url';
import { setTimeout as sleep } from 'node:timers/promises';

const load = createRequire(join(process.cwd(), 'package.json'));
const vite = dirname(load.resolve('vite/package.json'));
const { preview } = await import(
  pathToFileURL(join(vite, 'dist/node/index.js'))
);
const { chromium } = load('@playwright/test');
process.env.WEB_SHELL_E2E_USE_PREVIEW = '1';
const browser = await chromium.launch({
  executablePath: process.env.PROBE_CHROMIUM,
});

async function probe(reject) {
  const app = await preview({
    configFile: join(process.cwd(), 'vite.config.ts'),
    logLevel: 'error',
    preview: { host: '127.0.0.1', port: 0 },
  });
  const server = app.httpServer;
  const host = '127.0.0.1:' + server.address().port;
  const url = 'http://' + host + '/e2e/host-directory-picker-harness.html';
  const page = await browser.newPage({ serviceWorkers: 'block' });
  let connected = false;
  let closed = false;
  let replies = 0;
  const origins = [];
  try {
    const before = server.listeners('upgrade');
    await (await fetch(url)).text();
    const added = server
      .listeners('upgrade')
      .filter((fn) => !before.includes(fn));
    assert.equal(added.length, 1);
    // Keep the origin, the HTTP pages and the policy the same. In the control
    // case the lazy listener serves an ordinary HTTP response instead of a 101.
    if (reject) {
      server.removeListener('upgrade', added[0]);
      server.on('upgrade', (req, socket) => {
        if (req.headers['sec-websocket-protocol'] === 'vite-hmr') {
          replies++;
          socket.end(
            'HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: 0\r\n\r\n',
          );
        }
      });
    }
    await page.addInitScript(() => {
      window.blocked = [];
      document.addEventListener('securitypolicyviolation', (e) => {
        if (e.effectiveDirective === 'connect-src')
          window.blocked.push(e.effectiveDirective);
      });
    });
    page.on('websocket', (socket) => {
      origins.push(new URL(socket.url()).host);
      socket.on('close', () => {
        closed = true;
      });
      socket.on('framereceived', ({ payload }) => {
        if (
          typeof payload === 'string' &&
          JSON.parse(payload).type === 'connected'
        )
          connected = true;
      });
    });
    // Isolate Vite's injected client from the application and mock daemon.
    await page.route('**/e2e/host-directory-picker-harness.tsx*', (route) =>
      route.fulfill({ contentType: 'text/javascript', body: 'export {}' }),
    );
    const response = await page.goto(url);
    assert.equal(response.status(), 200);
    const policy = response.headers()['content-security-policy'];
    assert.match(policy, /connect-src 'self'/);
    for (let i = 0; i < 120 && !connected && !closed; i++) await sleep(100);
    const blocked = await page.evaluate(async () => {
      for (let i = 0; i < 2; i++)
        await new Promise((resolve) => requestAnimationFrame(resolve));
      return window.blocked;
    });
    console.log(
      JSON.stringify({ reject, connected, closed, replies, origins, blocked }),
    );
    assert.deepEqual(blocked, []);
    assert.deepEqual(origins, [host]);
    assert.equal(connected, !reject);
    assert.equal(closed, reject);
    assert.equal(replies, Number(reject));
    return policy;
  } finally {
    await page.close();
    await app.close();
  }
}
try {
  assert.equal(await probe(false), await probe(true));
} finally {
  await browser.close();
}
