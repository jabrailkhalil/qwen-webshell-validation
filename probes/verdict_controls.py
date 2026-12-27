"""Verify the failing assertions on the earlier classifier and two fixtures."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path("src/commands/review")
SOURCE = ROOT / "test-efficacy.ts"
GUEST = ROOT / "lib/guest-exec-bridge.e2e.test.ts"
REPORTER = ROOT / "test-efficacy.reporter.test.ts"
INTEGRATION = ROOT / "test-efficacy.integration.test.ts"
UNIT = ROOT / "test-efficacy.test.ts"


def check(files, cases):
    # Vitest quotes the strings it substitutes into parameterized titles.
    selectors = ["non-assertion-failure" if title.startswith("names ") else title.removesuffix(" is gated") for title in cases]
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


source, guest = SOURCE.read_bytes(), GUEST.read_bytes()
try:
    previous = os.environ["PREVIOUS"]
    SOURCE.write_bytes(subprocess.check_output([
        "git", "show", previous + ":packages/cli/" + SOURCE.as_posix()
    ]))
    missing = b", failureMessages: failed ? ['AssertionError: expected probe to pass'] : []"
    assert guest.count(missing) == 1
    GUEST.write_bytes(guest.replace(missing, b""))
    check([GUEST, REPORTER, INTEGRATION], [
        "snapshot mismatch is gated",
        "missing element is gated",
        "bounds the first diagnostic line",
        "keeps a failed suite with passing tests inconclusive",
        "skips mutants on a failing baseline: AssertionError",
        "skips mutants on a failing baseline: TypeError",
        "keeps test errors distinct from collection failures",
        "surfaces the close failure reason in the test-efficacy boundary note",
    ])
    GUEST.write_bytes(guest)
    entry = b"  'non-assertion-failure',\n]);"
    assert source.count(entry) == 1
    SOURCE.write_bytes(source.replace(entry, b"]);"))
    check([UNIT], ["names non-assertion-failure as the reason"])
finally:
    SOURCE.write_bytes(source)
    GUEST.write_bytes(guest)
