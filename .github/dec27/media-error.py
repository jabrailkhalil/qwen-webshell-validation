from pathlib import Path
import json
import subprocess
import tempfile

media = 'client/components/artifacts/MediaArtifactPreview.download.dom.test.tsx'
save = Path('client/utils/saveBlob.ts')
extra = Path('client/utils/download-retry.test.ts')
source = save.read_bytes()
needle = b'if (!isCancelled?.()) onError(error);'
assert source.count(needle) == 1
assert not extra.exists()


def check(label, files, passed, failed):
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp, "result.json")
        p = subprocess.run([
            'corepack', 'pnpm', 'exec', 'vitest', 'run', *files, '--maxWorkers=1',
            '--reporter=verbose', '--reporter=json', '--outputFile.json=' + str(report),
        ])
        result = json.loads(report.read_text())
    rows = [r for f in result['testResults'] for r in f['assertionResults']]
    failures = [r for r in rows if r['status'] == 'failed']
    print(label, 'passed', result['numPassedTests'], 'failed', len(failures), flush=True)
    assert p.returncode == int(failed != 0)
    assert result['numPassedTests'] == passed and len(rows) == passed + failed
    assert len(failures) == result['numFailedTests'] == failed
    if failed:
        assert {r['ancestorTitles'][-1] for r in failures} == {'img artifact downloads', 'video artifact downloads'}
        for row in failures:
            assert row['title'] == 'retries the original bytes on Android without losing the preview'
            detail = row['failureMessages'][0]
            print(row['fullName'], detail[:250], flush=True)
            assert 'AssertionError' in detail and ('Write failed' in detail or '.test.tsx:108' in detail or 'undefined' in detail)


try:
    check('Unmodified PR', [media], 4, 0)
    save.write_bytes(source.replace(needle, b'if (data) return;\n    ' + needle))
    check('Drop errors for supplied Blobs', [media], 2, 2)
    save.write_bytes(source)
    controls = Path('../../../probes/.github/dec27/retry.ts').read_text()
    assert controls.count('new Blob([],') == 1
    controls = controls.replace('new Blob([],', 'new Blob([new Uint8Array(16 * 1024 * 1024)],')
    controls = controls.replace('expect(bytes).toBeGreaterThan(1800);',
        'expect(bytes).toBeGreaterThan(1800);\n      expect(bytes).toBe(1880);')
    assert 'toBe(1880)' in controls and 'toBeLessThanOrEqual(2048)' in controls
    extra.write_text(controls)
    check('Restored PR and maximum escaped metadata', [media, str(extra)], 7, 0)
finally:
    save.write_bytes(source)
    extra.unlink(missing_ok=True)
