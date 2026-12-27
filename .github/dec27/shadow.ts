// The workflow prepends the upstream shadow fixture helpers to this file.
for (const fresh of [false, true]) {
  test(
    'preview socket in ' + (fresh ? 'a fresh context' : 'the project context'),
    async ({ page, browser, baseURL, browserName }) => {
      const context = fresh
        ? await browser.newContext({ baseURL, serviceWorkers: 'block' })
        : null;
      const target = context ? await context.newPage() : page;
      const times = { connected: 0, client: 0 };
      const seen: string[] = [];
      target.on('console', (m) => {
        // Vite 5 logs this only on receipt of the server's connected frame.
        if (m.text() === '[vite] connected.') times.connected++;
      });
      target.on('websocket', (s) => seen.push(new URL(s.url()).origin));
      target.on('response', (r) => {
        if (new URL(r.url()).pathname === '/@vite/client' && r.ok())
          times.client++;
      });
      await target.addInitScript(() => {
        const blocks: string[] = [];
        Object.assign(window, { previewConnectBlocks: blocks });
        document.addEventListener('securitypolicyviolation', (event) => {
          if (event.effectiveDirective === 'connect-src') {
            // Keep the address for diagnosis, never the socket query string.
            try {
              blocks.push(new URL(event.blockedURI).origin);
            } catch {
              blocks.push(event.effectiveDirective);
            }
          }
        });
      });
      const blocks = () =>
        target.evaluate(
          () =>
            (window as Window & { previewConnectBlocks: string[] })
              .previewConnectBlocks,
        );
      try {
        await setupScenario(target);
        const panel = await openOutputPanel(target, undefined, {
          shadow: true,
        });
        const table = panel
          .locator('section[aria-label="stdout"]')
          .getByRole('table');
        await expect(table).toBeVisible();
        expect(
          await table.evaluate((el) => el.getRootNode() instanceof ShadowRoot),
        ).toBe(true);
        await expect(table.locator('tbody tr')).toHaveCount(2);
        await expect.poll(() => times.client).toBe(1);
        if (process.env.EXPECT_BLOCK === 'yes') {
          await expect.poll(blocks).toContain('ws://127.0.0.1:24678');
          expect(times.connected).toBe(0);
        } else {
          await expect.poll(() => times.connected).toBe(1);
          expect(await blocks()).toEqual([]);
          expect(seen).toEqual([baseURL!.replace(/^http:/, 'ws:')]);
        }
      } finally {
        console.log(
          'socket evidence',
          JSON.stringify({
            browserName,
            fresh,
            times,
            seen,
            blocked: await blocks().catch(() => null),
          }),
        );
        await context?.close();
      }
    },
  );
}
