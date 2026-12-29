"""Run a real Vitest workspace through the bundled review test-efficacy helper."""
import json
from pathlib import Path
import subprocess as sp
import tempfile

cli = Path("dist/cli.js").resolve(strict=True)
prefix = 'packages/lib/src/'
import os
version=os.environ['VITEST_VERSION']
cases = {
    'reset': ("it('clears', () => { reset(); expect(state.size).toBe(0) })", 'gated'),
    'quiet': ("it('unchanged', () => expect(state.size).toBe(1))", 'inert'),
    'soft-custom': ("""expect.extend({
      toBeEmpty() { return { pass: state.size === 0, message: () => 'not empty' } }
    })
    it('soft', () => { reset(); expect.soft(state).toBeEmpty() })""", 'gated'),
    'throw-soft': ("""expect.extend({
      toBeEmpty() { if (state.size) throw new Error('not empty'); return { pass:true, message: () => '' } }
    })
    it('soft', () => { reset(); expect.soft(state).toBeEmpty() })""", 'gated'),
    'soft-async': ("""expect.extend({
      async toBeEmpty() { return { pass: state.size === 0, message: () => 'not empty' } }
    })
    it('soft', async () => { reset(); await expect.soft(state).toBeEmpty() })""", 'gated'),
    'no-snapshot': ("it('missing', () => {reset(); if (state.size) expect(state.size).toMatchSnapshot()})", 'inconclusive'),
    'bad-properties': ("it('usage', () => {reset(); if (state.size) expect(5).toMatchSnapshot({x:1})})", 'inconclusive'),
    'plain-error': ("""it('runtime', () => {
        reset()
        if (state.size) throw new Error('not empty')
    })""", 'inconclusive'),
    'uvu': ("import * as assert from 'uvu/assert'; it('uvu', () => {reset(); assert.is(state.size,0)})",'gated'),
    'sinon': ("import sinon from 'sinon'; it('sinon', () => {reset(); sinon.assert.match(state.size,0)})",'gated'),
}

if version.startswith('4.'):
    cases = {k:v for k,v in cases.items() if k in ['reset','quiet']}
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    repo, tree = root/'example', root/'checkout'
    repo.mkdir()

    def git(*args):
        return sp.check_output([
            'git', '-c', 'user.name=jabrailkhalil',
            '-c', 'user.email=jabrailkhalil@users.noreply.github.com', *args
        ], cwd=repo, text=True).strip()

    git('init', '-q', '-b', 'main')
    (repo/'.gitignore').write_text('node_modules/\n')
    (repo/'package.json').write_text(json.dumps({
        "name": "local-check", "packageManager": "pnpm@11.24.0", "private": True, "workspaces": ["packages/*"],
        "devDependencies": {"vite": ("5.4.21" if version=="3.2.7" else "7.3.6"), "vitest": version, "sinon":"19.0.2", "uvu":"0.5.6"}
    }))
    if version.startswith('4.'):
        manifest = {"name":"local-check","private":True,"workspaces":["packages/*"],"devDependencies":{"vite":"7.3.6","vitest":version}}
        (repo/'package.json').write_text(json.dumps(manifest))
    (repo/prefix).mkdir(parents=True)
    (repo/'packages/lib/package.json').write_text('{"name":"local-lib","type":"module","private":true}')
    src = repo/prefix/'reset.ts'
    src.write_text("export const state = new Set([1])\nexport function reset() {\n}\n")
    git('add', '.')
    git('commit', '-qm', 'Initial state')
    base = git('rev-parse', 'HEAD')
    src.write_text("export const state = new Set([1])\nexport function reset() {\n  state.clear();\n}\n")
    files = [dict(path=prefix+'reset.ts', kind='source')]
    expected = {}
    for key, (body, verdict) in cases.items():
        name = prefix+key+'.test.ts'
        (repo/name).write_text(
            "import { afterEach, beforeEach, expect, it } from 'vitest'\n"
            "import { reset, state } from './reset.js'\n" + body + "\n"
        )
        files.append(dict(path=name, kind='test'))
        expected[name] = verdict
    git('add', 'packages')
    git('commit', '-qm', 'Clear the set and add real tests')
    git('worktree', 'add', '-q', '--detach', str(tree), 'HEAD')
    if version.startswith('3.'):
        sp.run(['npm','install','--no-package-lock','--ignore-scripts','--no-fund','--no-audit'],cwd=tree,check=True)
    else:
        # Use the same Vitest and Vite pair as packages/harness on a real
        # directory, which the review command can share with its worktree.
        sp.run(['npm','install','--no-package-lock','--ignore-scripts','--legacy-peer-deps','--no-fund','--no-audit'],cwd=tree,check=True)
    assert json.loads((tree/'node_modules/vitest/package.json').read_text())['version'] == version
    plan, out = root/'files.json', root/'result.json'
    plan.write_text(json.dumps(dict(files=files)))
    sp.run(['node', str(cli), 'review', 'test-efficacy', str(plan), '--worktree', str(tree),
            '--base', base, '--out', str(out)], cwd=tree, check=True)
    data = json.loads(out.read_text())
    print(json.dumps(data, indent=2)[:9000], flush=True)
    assert not data['unreachable']
    assert 'dependency farm incomplete' not in json.dumps(data)
    assert len(data['probed']) == len(expected)
    print('Vitest',version,'harnessValidated',data['harnessValidated'],flush=True)
    verdicts={row['file'].split('/')[-1].split('.')[0]:row['verdict'] for row in data['probed']}
    reasons={row['file'].split('/')[-1].split('.')[0]:row['reason'] for row in data['inconclusive']}
    print('observed',version,verdicts,reasons,flush=True)
    if version=='3.2.7':
        assert data['harnessValidated'] is True
        assert data['mutants']['killed']==1
        for key in ['reset','soft-custom','throw-soft','soft-async']:
            assert verdicts[key]=='gated',key
        assert verdicts['quiet']=='inert'
        for key in ['plain-error','sinon','uvu','no-snapshot','bad-properties']:
            assert verdicts[key]=='inconclusive'
            assert reasons[key]=='unclassified-body-failure',key
    else:
        note=json.dumps(data)
        assert data['harnessValidated'] is None
        assert reasons['quiet']=='control-inconclusive'
        assert reasons['reset']=='reporter-unavailable'
        assert 'no assertion metadata' in note
        assert 'stayed green' not in note and 'did not turn the run red' not in note
        assert data['mutants']['killed']==data['mutants']['survived']==0
        assert all(v=='inconclusive' for v in verdicts.values())
    assert not git('-C', str(tree), 'status', '--porcelain')
