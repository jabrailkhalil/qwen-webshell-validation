"""Verify the failing assertions on the earlier classifier and a query mutation."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path("src/commands/review")
SOURCE = ROOT / "test-efficacy.ts"
REPORTER = ROOT / "test-efficacy.reporter.test.ts"
INTEGRATION = ROOT / "test-efficacy.integration.test.ts"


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


source, reporter = SOURCE.read_bytes(), REPORTER.read_bytes()
try:
    previous = os.environ["PREVIOUS"]
    SOURCE.write_bytes(subprocess.check_output([
        "git", "show", previous + ":packages/cli/" + SOURCE.as_posix()
    ]))
    # The previous code has only the JSON reporter. Remove the extra
    # reporter import and argument. Leave the fixtures and assertions intact.
    assert reporter.count(b"PROBE_REPORTER,") == 2
    REPORTER.write_bytes(reporter.replace(b"PROBE_REPORTER,", b""))
    check([REPORTER, INTEGRATION], [
        "unassociated label",
        "beforeEach assertion",
        "afterEach assertion",
        "cleanup assertion",
        "flattens the test diagnostic",
        "flattens the suite diagnostic",
        "empty peer: true",
        "empty peer: false",
    ])
    REPORTER.write_bytes(reporter)
    name = b"error.name === 'TestingLibraryElementError' ||"
    assert source.count(name) == 1
    SOURCE.write_bytes(source.replace(name, b""))
    check([REPORTER], ["ambiguous query"])
finally:
    SOURCE.write_bytes(source)
    REPORTER.write_bytes(reporter)
