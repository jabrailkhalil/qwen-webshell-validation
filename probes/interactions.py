"""Run extra Web Shell assertions, then check each against one deliberate edit."""

import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile


def vitest(files, title=None):
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp, "results.json")
        args = [
            "corepack", "pnpm", "exec", "vitest", "run", *map(str, files),
            "--maxWorkers=2", "--reporter=json", f"--outputFile={report}",
        ]
        if title:
            args.extend(["-t", title])
        result = subprocess.run(args)
        suite = json.loads(report.read_text())
    cases = [case for group in suite["testResults"] for case in group["assertionResults"]]
    failed = [case for case in cases if case["status"] == "failed"]
    print(title or "No mutation", suite["numPassedTests"], "passed",
          [(case["title"], case["failureMessages"][0][:240]) for case in failed], flush=True)
    if not title:
        assert result.returncode == 0 and suite["success"]
        assert cases and all(case["status"] == "passed" for case in cases)
        return
    assert result.returncode == 1 and not suite["success"]
    assert len(failed) == suite["numFailedTests"] == 1 and suite["numPassedTests"] == 0
    assert re.search(title, failed[0]["title"])
    assert "AssertionError" in failed[0]["failureMessages"][0]


def run(mode):
    base = Path("client/components")
    if mode == "docx-events":
        source = Path("client/utils/saveBlob.ts")
        files = [base / "artifacts/DocxPreview.test.tsx"]
        guard = "if (!nativeBridge()) return;"
        prevent = "event.preventDefault();"
        changes = [
            (0, prevent, "", "sends the loaded file to the native download bridge"),
            (0, guard + "\n  " + prevent, prevent + "\n  " + guard,
             "keeps the browser link live without a native bridge"),
        ]
    else:
        assert mode == "folder-controls"
        source = base / "dialogs/AddWorkspaceDialog.tsx"
        files = [source.with_name(f"AddWorkspaceDialog{x}.test.tsx")
                 for x in ("", ".folder-browser", ".touch-inputs")]
        layout = "scrolls once on entering a short layout"
        changes = [
            (0, " && !path.startsWith('ssh://')", "", "submits an SSH URL with Enter"),
            (1, "allowFullscreen={browseDirectories}", "allowFullscreen={true}",
             "exposes fullscreen only for browsing .*false"),
            (2, "!compact || wasCompact || !input", "!compact || !input", layout),
            (2, "if (active instanceof HTMLInputElement && active !== input) return;", "", layout),
        ]
    content = source.read_text()
    vitest(files)
    try:
        for index, before, after, title in changes:
            assert content.count(before) == 1, before
            print(f"Negative control: {before!r} -> {after!r}", flush=True)
            source.write_text(content.replace(before, after))
            vitest([files[index]], title)
    finally:
        source.write_text(content)


if __name__ == "__main__":
    run(sys.argv[1])
