"""Run a real Vitest workspace through the bundled review test-efficacy helper."""
import json
from pathlib import Path
import subprocess as sp
import tempfile

cli = Path("dist/cli.js").resolve(strict=True)
prefix = 'packages/lib/src/'
cases = {
    'reset': ("it('clears', () => { reset(); expect(state.size).toBe(0) })", 'gated'),
    'quiet': ("it('unchanged', () => expect(state.size).toBe(1))", 'inert'),
    'custom': ("""expect.extend({
        toBeEmpty() { return { pass: state.size === 0, message: () => 'not empty' } }
    })
    it('matcher', () => { reset(); expect(state).toBeEmpty() })""", 'gated'),
    'async-cleanup': ("""beforeEach(() => async () => {
        await Promise.resolve()
        expect(state.size).toBe(0)
    })
    it('passes', () => reset())""", 'inconclusive'),
    'stackless-cleanup': ("""Error.stackTraceLimit = 0
    beforeEach(() => () => expect(state.size).toBe(0))
    it('passes', () => reset())""", 'inconclusive'),
    'finished': ("""Error.stackTraceLimit = 0
    it('passes', ({onTestFinished}) => {
        onTestFinished(() => expect(state.size).toBe(0))
        reset()
    })""", 'inconclusive'),
    'plain-error': ("""it('runtime', () => {
        reset()
        if (state.size) throw new Error('not empty')
    })""", 'inconclusive'),
    'body-and-cleanup': ("""afterEach(() => expect(state.size).toBe(0))
    it('both', () => { reset(); expect(state.size).toBe(0) })""", 'gated'),
}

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
        "name": "local-check", "private": True, "workspaces": ["packages/*"],
        "devDependencies": {"vitest": "3.2.7"}
    }))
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
    sp.run(['npm', 'install', '--no-package-lock', '--ignore-scripts', '--no-audit', '--no-fund'],
           cwd=tree, check=True)
    assert json.loads((tree/'node_modules/vitest/package.json').read_text())['version'] == '3.2.7'
    plan, out = root/'files.json', root/'result.json'
    plan.write_text(json.dumps(dict(files=files)))
    sp.run(['node', str(cli), 'review', 'test-efficacy', str(plan), '--worktree', str(tree),
            '--base', base, '--out', str(out)], cwd=tree, check=True)
    data = json.loads(out.read_text())
    print(json.dumps(data, indent=2)[:9000], flush=True)
    assert not data['unreachable']
    assert len(data['probed']) == len(expected)
    assert {row['file']: row['verdict'] for row in data['probed']} == expected
    assert len(data['inconclusive']) == 4
    assert all(row['reason'] == 'non-assertion-failure' for row in data['inconclusive'])
    assert data['harnessValidated'] is True
    assert data['mutants']['killed'] == 1
    assert not git('-C', str(tree), 'status', '--porcelain')
    print("Verified 8 file verdicts, a positive control, a killed mutant and an unchanged worktree.")
