from pathlib import Path
import json, tempfile, subprocess as sp
lib = Path("src/commands/review")
changed = ['test-efficacy-probe-reporter.ts','test-efficacy.ts']
saved = {lib/f: (lib/f).read_bytes() for f in changed}
prior = '63b9bbd08f1a57a8f489b4e2a37f9533b639cdb0'
try:
    for f in saved:
        f.write_bytes(sp.check_output(['git','show',prior+':packages/cli/'+str(f)]))
    with tempfile.TemporaryDirectory() as work:
        path=Path(work)/'before.json'
        proc=sp.run(['corepack','pnpm','exec','vitest','run','--maxWorkers=1','--minWorkers=1',
            'src/commands/review/test-efficacy.reporter.test.ts','src/commands/review/test-efficacy.integration.test.ts',
            '--reporter=default','--reporter=json','--outputFile.json='+str(path)])
        assert proc.returncode==1
        data=json.loads(path.read_text())
        rows=[r for f in data['testResults'] for r in f['assertionResults'] if r['status']=='failed']
        print('Previous source regression failures:',len(rows),flush=True)
        for r in rows: print(r['title'],r['failureMessages'][0].splitlines()[0][:230],flush=True)
        assert any('soft' in r['title'].lower() for r in rows)
        assert all('AssertionError' in r['failureMessages'][0] for r in rows)
finally:
    for f,b in saved.items():f.write_bytes(b)
