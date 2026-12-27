// @vitest-environment jsdom
import { Blob as NodeBlob } from 'node:buffer';
import { describe, it, expect, vi, afterEach } from 'vitest';
import { installBridge } from '../test/download-bridge';
import { handleNativeDownload, saveBlob } from './saveBlob.js';

describe('Download bridge edge cases', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });
  it.each(['\x01', '\ud800'])(
    'bounds escaped metadata for %j',
    async (character) => {
      vi.stubGlobal('Blob', NodeBlob);
      const { bridge } = installBridge();
      await saveBlob(
        new Blob([], { type: '"'.repeat(160) }),
        character.repeat(500),
      );
      const text = bridge.postMessage.mock.calls[0][0] as string;
      const message = JSON.parse(text);
      expect(message.name).toBe(character.repeat(255));
      expect(message.mime).toBe('"'.repeat(127));
      const bytes = new TextEncoder().encode(text).length;
      console.log('metadata bytes', bytes);
      expect(bytes).toBeGreaterThan(1800);
      expect(bytes).toBeLessThanOrEqual(2048);
    },
  );

  it('reports a failed write of a supplied Blob once and permits retry', async () => {
    vi.stubGlobal('Blob', NodeBlob);
    const { bridge, reply, frames } = installBridge();
    const post = bridge.postMessage.getMockImplementation()!;
    const link = document.createElement('a');
    link.href = 'blob:local';
    link.download = 'report.txt';
    const original = new Blob(['Qwen export']);
    const onError = vi.fn();
    const preventDefault = vi.fn();
    const fetch = vi.fn();
    vi.stubGlobal('fetch', fetch);
    bridge.postMessage.mockImplementation((message) => {
      if (typeof message === 'string' && JSON.parse(message).op === 'finish') {
        reply('choosing');
        reply('error', { error: 'Could not save the download.' });
      } else post(message);
    });
    handleNativeDownload(
      { currentTarget: link, preventDefault },
      onError,
      undefined,
      original,
    );
    await vi.waitFor(() => expect(onError).toHaveBeenCalledOnce());
    expect(onError).toHaveBeenCalledWith(
      expect.objectContaining({ message: 'Could not save the download.' }),
    );
    expect(preventDefault).toHaveBeenCalledOnce();
    bridge.postMessage.mockImplementation(post);
    await saveBlob(original, link.download);
    expect(frames).toHaveLength(2);
    for (const frame of frames) {
      expect(new TextDecoder().decode(frame.slice(36))).toBe('Qwen export');
    }
    expect(fetch).not.toHaveBeenCalled();
    expect(onError).toHaveBeenCalledOnce();
    expect(bridge.removeEventListener).toHaveBeenCalledTimes(2);
  });
});
