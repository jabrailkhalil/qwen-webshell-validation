// @vitest-environment jsdom
import { Blob as NodeBlob } from 'node:buffer';
import { act } from 'react';
import { createRoot } from 'react-dom/client';
import { expect, it, vi } from 'vitest';
import { I18nProvider } from '../../i18n';
import { installBridge } from '../../test/download-bridge';
import { WorkspaceFileDownloadFrame } from './WorkspaceFileDownloadBar';

it.each(['cancelled', 'saved'])('workspace Save picker replies %s', async (state) => {
  vi.useFakeTimers();
  vi.stubGlobal('Blob', NodeBlob);
  const { bridge, frames, reply } = installBridge(false);
  const anchor = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  const host = document.createElement('div');
  document.body.appendChild(host);
  const root = createRoot(host);
  const actions = {
    stat: vi.fn().mockResolvedValue({ type: 'file', sizeBytes: 5, modifiedMs: 1 }),
    readFileBytes: vi.fn().mockResolvedValue({
      offset: 0,
      sizeBytes: 5,
      returnedBytes: 5,
      contentBase64: 'aGVsbG8=',
    }),
  };
  try {
    await act(async () => root.render(
      <I18nProvider language="en">
        <WorkspaceFileDownloadFrame
          workspacePath="reports/q4/summary.md"
          workspaceActions={actions}
          mimeType="text/markdown"
        >
          <div>preview</div>
        </WorkspaceFileDownloadFrame>
      </I18nProvider>,
    ));
    const button = host.querySelector<HTMLButtonElement>(
      'button[aria-label="Download summary.md"]',
    )!;
    const indicator = () => ({
      downloaded: button.dataset.downloaded,
      check: Boolean(button.querySelector('.lucide-check')),
      download: Boolean(button.querySelector('.lucide-download')),
    });
    const idle = { downloaded: undefined, check: false, download: true };
    const confirmed = { downloaded: 'true', check: true, download: false };
    expect(indicator()).toEqual(idle);
    await act(async () => button.click());
    const calls = bridge.postMessage.mock.calls;
    expect(calls).toHaveLength(3);
    const begin = JSON.parse(String(calls[0]![0]));
    expect(begin).toMatchObject({ v: 1, op: 'begin', name: 'summary.md', size: 5 });
    expect(frames).toHaveLength(1);
    expect(new TextDecoder().decode(frames[0]!.slice(36))).toBe('hello');
    expect(JSON.parse(String(calls[2]![0]))).toEqual({ v: 1, id: begin.id, op: 'finish' });
    expect(button.disabled).toBe(true);
    expect(indicator()).toEqual(idle);

    await act(async () => reply(state));
    expect(button.disabled).toBe(false);
    expect(anchor).not.toHaveBeenCalled();
    expect(host.querySelector('[role="alert"]')).toBeNull();
    const immediate = indicator();
    act(() => { vi.advanceTimersByTime(1499); });
    const at1499ms = indicator();
    act(() => { vi.advanceTimersByTime(1); });
    expect(indicator()).toEqual(idle);
    const expected = state === 'saved' ? confirmed : idle;
    expect({ immediate, at1499ms }).toEqual({ immediate: expected, at1499ms: expected });
  } finally {
    act(() => root.unmount());
    host.remove();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    vi.useRealTimers();
  }
});
