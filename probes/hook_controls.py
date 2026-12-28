"""Verify the failing assertions on the earlier classifier and a query mutation."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path("src/commands/review")
SOURCE = ROOT / "test-efficacy.ts"
REPORTER = ROOT / "test-efficacy.reporter.test.ts"
DIAGNOSTICS = ROOT / "test-efficacy.diagnostics.test.ts"


def check(files, cases):
    # Vitest quotes the strings it substitutes into parameterized titles.
    selectors = [title.replace(" ", r"""['"]? ['"]?""") for title in cases]
    with tempfile.TemporaryDirectory() as work:
        path = Path(work, "vitest.json")
        result = subprocess.run([
            "corepack", "pnpm", "exec", "vitest", "run", *map(str, files),
            "-t", "|".join(selectors), "--maxWorkers=1", "--reporter=json",
            "--outputFile=" + str(path)
        ])
        report = json.loads(path.read_text())
    rows = [item for group in report["testResults"] for item in group["assertionResults"]]
    failures = [item for item in rows if item["status"] == "failed"]
    for row in failures:
        print("Observed:", row["title"], row["failureMessages"][0][:160], flush=True)
    assert result.returncode == 1 and not report["success"]
    assert report["numPassedTests"] == 0
    assert len(failures) == report["numFailedTests"] == len(cases)
    for title in cases:
        match, = [row for row in failures if title in row["title"].replace("'", "").replace('"', "")]
        assert match["failureMessages"][0].startswith("AssertionError")
    print("Verified", len(cases), "expected assertion failures", flush=True)


PLUGIN = ROOT / "test-efficacy-probe-reporter.ts"
BOXED = ROOT / "test-efficacy.boxed.test.ts"
GUEST = ROOT / "lib/guest-exec-bridge.e2e.test.ts"
source, reporter, plugin = SOURCE.read_bytes(), REPORTER.read_bytes(), PLUGIN.read_bytes()


def replace(file, data, old, new):
    assert data.count(old) == 1
    file.write_bytes(data.replace(old, new))


def prior(name):
    return subprocess.check_output([
        "git", "show", os.environ[name] + ":packages/cli/" + SOURCE.as_posix()
    ])


try:
    SOURCE.write_bytes(prior("PREVIOUS"))
    # Before R2 there was no supplemental reporter. Preserve every assertion.
    assert reporter.count(b"PROBE_REPORTER,") == 1
    replace(REPORTER, reporter.replace(b"PROBE_REPORTER,", b""),
            b"import { PROBE_REPORTER } from './test-efficacy-probe-reporter.js';", b"")
    check([REPORTER, DIAGNOSTICS], [
        "unassociated label",
        "beforeEach assertion",
        "afterEach assertion",
        "cleanup assertion",
        "flattens the test diagnostic",
        "flattens the suite diagnostic",
        "empty peer: true",
        "empty peer: false",
    ])
    # R2 exported the reporter directly from the classifier module.
    SOURCE.write_bytes(prior("R2"))
    replace(REPORTER, reporter, b"./test-efficacy-probe-reporter.js", b"./test-efficacy.js")
    check([REPORTER], ["async cleanup", "stackless cleanup", "stackless onTestFinished", "custom matcher"])
    SOURCE.write_bytes(source)
    REPORTER.write_bytes(reporter)

    replace(PLUGIN, plugin, b"error.name === 'TestingLibraryElementError' ||", b"")
    check([REPORTER], ["ambiguous query"])
    replace(PLUGIN, plugin, b".slice(first)", b".slice(0)")
    check([REPORTER], ["previous attempt failed in cleanup"])
    PLUGIN.write_bytes(plugin)

    replace(SOURCE, source, b"if (entry.verdict !== 'inconclusive') return [];", b"")
    check([DIAGNOSTICS], ["empty peer: true"])
    replace(SOURCE, source, b"causes.sort()", b"causes")
    check([DIAGNOSTICS], ["empty peer: true"])

    # Drop only the extra reporter in both shell transports. Keep filenames.
    replace(SOURCE, source, b"quotedArgs = probeArgs.map", b"quotedArgs = probes.map")
    check([BOXED, GUEST], ["spawns bwrap with allowlisted env", "surfaces the close failure reason in the test-efficacy boundary note"])
finally:
    SOURCE.write_bytes(source)
    REPORTER.write_bytes(reporter)
    PLUGIN.write_bytes(plugin)
