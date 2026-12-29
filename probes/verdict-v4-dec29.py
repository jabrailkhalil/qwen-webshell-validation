"""Classify actual assertion metadata before running the bundled control check."""
from pathlib import Path
import tempfile, subprocess as sp, json, os

source = Path("packages/cli/src/commands/review/test-efficacy-probe-reporter.ts").read_bytes()
reporter = sp.check_output(['node', '--input-type=module', '-e',
    "import { readFileSync } from 'node:fs'; const m = await import('data:text/javascript;base64,'+readFileSync(0).toString('base64')); process.stdout.write(m.PROBE_REPORTER)"],
    input=source).decode()
env = {k:os.environ[k] for k in ["PATH","HOME","CI"]}

bin=Path('packages/harness/cli/node_modules/vitest/vitest.mjs').resolve(strict=True)
v=json.loads((bin.parent/'package.json').read_text())['version']
assert v=='4.1.12',v
with tempfile.TemporaryDirectory() as work:
    wd=Path(work)
    mod=wd/'node_modules'
    mod.mkdir()
    (mod/'vitest').symlink_to(bin.parent,target_is_directory=True)
    (wd/'package.json').write_text('{"type":"module","private":true}')
    body="import { it, expect } from 'vitest'; it('baseline',()=>expect(1).toBe(1))"
    injected=";import { it as __qcIt, expect as __qcExpect } from 'vitest'; __qcIt('QWEN-REVIEW-POSITIVE-CONTROL', () => { __qcExpect(1).toBe(2); });"
    for extra, inject in [([],False),([],True),([reporter],True)]:
        (wd/'positive.test.js').write_text(body+(injected if inject else ''))
        p=sp.run(['node',str(bin),'run','--reporter=json',*extra],cwd=wd,env=env,capture_output=True,text=True,timeout=45)
        print('Vitest',v,'reporter',bool(extra),'injected',inject,'exit',p.returncode,'stderr',p.stderr[:320],flush=True)
        assert p.returncode==int(inject)
        data=json.loads(p.stdout)
        rows=[r for f in data['testResults'] for r in f['assertionResults']]
        for r in rows:
            print(v,r['title'],r['status'],r.get('meta',{}),[x.splitlines()[0][:85] for x in r.get('failureMessages',[])],flush=True)
        assert len(rows)==1+int(inject)
        assert all(r['status']==('passed' if r['title']=='baseline' else 'failed') for r in rows)
