from pathlib import Path
import subprocess as sp
import tempfile
import json

root = Path("source/packages/web-shell")
spec = root / 'client/e2e/web-shell.browser-notifications.spec.ts'
initial = spec.read_text()
point = '    const clientOperatingSystem = await page.evaluate('
assert initial.count(point)==1
ua = '''  test.beforeEach(async ({ page }) => {
    await page.addInitScript(({ userAgent, platform, maxTouchPoints }) => {
      for (const [key, value] of Object.entries({userAgent, platform, maxTouchPoints})) {
        Object.defineProperty(navigator, key, { configurable: true, get: () => value });
      }
    }, { userAgent: profile.ua, platform: profile.platform, maxTouchPoints: profile.touch });
  });'''
profiles = '''
for (const profile of [
  {device:'iPhone', platform:'iPhone', ua:'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X)', touch:5, expected:'ios'},
  {device:'iPad', platform:'MacIntel', ua:'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', touch:5, expected:'ios'},
  {device:'Android', platform:'Linux armv8l', ua:'Mozilla/5.0 (Linux; Android 14; Pixel 8)', touch:5, expected:'other'},
  {device:'Mac', platform:'MacIntel', ua:'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', touch:0, expected:'macos'}
]) {
  test.describe(profile.device, () => {
'''
a=initial.rindex("for (const kind of",0,initial.index('exposes interactive browser notification help'))
b=initial.index("test('attempts permission once",a)
suite=initial[a:b]
old=initial[:a]+profiles+ua+'\n'+suite+'\n  });\n}\n'
start=old.index(point)
end=old.index("    if (clientOperatingSystem === 'other')",start)
fixed=old[:start]+'''    const clientOperatingSystem = profile.expected;
    if (clientOperatingSystem === 'ios') {
      await expect(help).toContainText('On iPhone and iPad, add this app to your Home Screen');
      await expect(help.locator('details')).toHaveCount(0);
    }
'''+old[end:]
with tempfile.TemporaryDirectory() as tmp:
    try:
        for tag, body in [('original',old),('pinned',fixed)]:
            spec.write_text(body)
            with open(Path(tmp)/'report.json','w+') as out:
                proc=sp.run(['node','../../node_modules/playwright/cli.js','test',spec.name,'--project=chromium','--workers=2','--retries=0','--reporter=json','-g','exposes interactive browser notification help'],cwd=root,stdout=out)
                out.seek(0)
                data=json.load(out)
            cases=[]
            def walk(suite):
                for sub in suite.get('suites',[]):walk(sub)
                for case in suite.get('specs',[]):
                    result=case['tests'][0]['results'][0]
                    msg=result.get('error',{}).get('message','')
                    print(tag,suite['title'],case['title'],result['status'],msg[:850],flush=True)
                    cases.append((suite['title'],result['status'],msg))
            for r in data['suites']:walk(r)
            assert len(cases)==8
            failures=[(d,m) for d,s,m in cases if s!='passed']
            if tag=='original':
                assert sorted(d for d,m in failures)==['iPad','iPad','iPhone','iPhone']
                for d,m in failures:
                    assert ('macOS' if d=='iPad' else 'not recognized') in m
            else:
                assert not failures and proc.returncode==0
    finally:
        spec.write_text(initial)
