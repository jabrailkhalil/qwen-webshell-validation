import json
from pathlib import Path
import subprocess as sp
import tempfile

shell = Path('source/packages/web-shell')
component = shell / 'client/components/ChatEditor.test.tsx'
helper = shell / 'client/components/toolbarDropdown.ts'
original = component.read_bytes()
production = helper.read_bytes()
sp.run(['git', 'apply', '../focused-row.patch'], cwd='source', check=True)
candidate = component.read_bytes()
guard = b'(!mobileFocused || contextMenuOpen)'
assert production.count(guard) == 1
try:
    with tempfile.TemporaryDirectory() as tmp:
        for label, src, test, expected in [
            ('original without menu exception', b'!mobileFocused', original, 0),
            ('extended without menu exception', b'!mobileFocused', candidate, 1),
            ('extended on main', guard, candidate, 0),
        ]:
            helper.write_bytes(production.replace(guard, src))
            component.write_bytes(test)
            report = Path(tmp) / (label + '.json')
            cmd = ['corepack', 'pnpm', 'exec', 'vitest', 'run', 'client/components/ChatEditor.test.tsx',
                   '-t', 'switches mobile context placement', '--reporter=json', '--outputFile='+str(report)]
            code = sp.run(cmd, cwd=shell).returncode
            result = json.loads(report.read_text())
            tests = [t for group in result['testResults'] for t in group['assertionResults'] if t['status'] in ['passed','failed']]
            assert len(tests) == 1
            case = tests[0]
            print(label, case['title'], case['status'], case['failureMessages'][:1], flush=True)
            assert result['numFailedTests'] == code == expected
            if expected:
                assert 'expected false to be true' in str(case['failureMessages'])
finally:
    helper.write_bytes(production)
    component.write_bytes(candidate)
