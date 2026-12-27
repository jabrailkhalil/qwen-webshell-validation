"""Verify the download metadata boundary using an Android emulator."""

from pathlib import Path
import re
import subprocess
import time
import xml.etree.ElementTree as ET

APP = Path("app/src")
PKG = Path("java/com/qwen/mobileshell")
SOURCE = APP / "main" / PKG / "NativeDownloads.kt"
TEST = APP / "androidTest" / PKG / "DownloadsDeviceTest.kt"
REPORT = Path("app/build/outputs/androidTest-results/connected")
CLASS = "com.qwen.mobileshell.DownloadsDeviceTest"
BOUNDARY = "validatesTheDeclaredSizeBeforeAcceptingAnyFrames"
MISSING = "missingSizeDoesNotMeanAnEmptyFile"
EXTRA = """
    @Test fun missingSizeDoesNotMeanAnEmptyFile() = fixture { f ->
        val request = JSONObject(begin()).apply { remove("size") }
        f.reject(request.toString(), "Android downloads are limited to 16 MiB.")
        assertTrue(f.intents.isEmpty())
        f.send(begin(0))
        assertEquals("ready", f.state())
    }

"""


def check(method, failure=None):
    command = [
        "./gradlew", "connectedDebugAndroidTest",
        f"-Pandroid.testInstrumentationRunnerArguments.class={CLASS}#{method}",
    ]
    start = time.time()
    result = subprocess.run(command)
    cases = [
        case
        for report in REPORT.rglob("TEST-*.xml")
        if report.stat().st_mtime >= start
        for case in ET.parse(report).iter("testcase")
    ]
    assert len(cases) == 1, [(c.get("name"), c.get("classname")) for c in cases]
    case = cases[0]
    assert case.get("name") == method and case.get("classname") == CLASS
    assert case.find("skipped") is None
    if failure is None:
        assert result.returncode == 0 and not list(case.iter("failure")) and not list(case.iter("error"))
        print("PASS original controller:", method, flush=True)
        return
    assert result.returncode != 0
    faults = case.findall("failure") + case.findall("error")
    assert len(faults) == 1
    message = faults[0].get("message", "") + "\n" + "".join(faults[0].itertext())
    plain = re.sub(r"[\[\]<>]", "", message)
    expected, actual = failure
    needle = f"expected:{expected} but was:{actual}"
    assert needle in plain, message[:1800]
    print("DETECTED", method, needle, flush=True)


def replace_once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def main():
    source, tests = SOURCE.read_text(), TEST.read_text()
    controls = [
        ("exclusive limit", "0.0..DownloadBuffer.MAX_SIZE.toDouble()",
         "0.0..(DownloadBuffer.MAX_SIZE - 1).toDouble()", BOUNDARY, ("ready", "error")),
        ("fractional size accepted", " || size.toDouble() != size.toInt().toDouble()",
         "", BOUNDARY, ("error", "ready")),
        ("missing size treated as zero", 'command.opt("size") as? Number',
         '(command.opt("size") ?: 0) as? Number', MISSING, ("error", "ready")),
    ]
    try:
        check(BOUNDARY)
        marker = f"    @Test fun {BOUNDARY}()"
        TEST.write_text(replace_once(tests, marker, EXTRA + marker))
        check(MISSING)
        for label, old, new, method, failure in controls:
            print("Control:", label, flush=True)
            SOURCE.write_text(replace_once(source, old, new))
            check(method, failure)
    finally:
        SOURCE.write_text(source)
        TEST.write_text(tests)
    print("Verified two passing cases and three specific assertion failures.", flush=True)


if __name__ == "__main__":
    main()
