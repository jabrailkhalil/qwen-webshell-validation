"""Feed the same real saveBlob bundle to both Android builds on a disposable CI device."""
import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import queue
import re
import subprocess
import threading
import time
from xml.etree import ElementTree

APP = "com.qwen.mobileshell"
URL = "http://127.0.0.1:8870"
LIMIT = 16 * 1024**2
BINARY = "qwen-roundtrip.bin"
SIZE = 2 * 65536 + 1
proof = Path("proof")
requests = queue.Queue()
results = queue.Queue()


class Loopback(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body=b"", mime="text/plain", status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.partition("?")[0]
        if path == "/next":
            try:
                task = requests.get_nowait()
            except queue.Empty:
                return self.send(status=204)
            return self.send(json.dumps(task).encode(), "application/json")
        if path == "/save.js":
            return self.send(Path("save.js").read_bytes(), "text/javascript")
        if path == "/":
            return self.send(Path("probe.html").read_bytes(), "text/html; charset=utf-8")
        return self.send(status=404)

    def do_POST(self):
        size = int(self.headers.get("Content-Length", "0"))
        if self.path != "/event" or not 0 < size < 4096:
            return self.send(status=400)
        data = json.loads(self.rfile.read(size))
        print("WebView", data)
        results.put(data)
        self.send(status=204)


def adb(*args):
    client = ["adb", "-s", "emulator-5582"]
    command = [*client, *map(str, args)]
    result = subprocess.run(command, capture_output=True, timeout=90)
    if result.returncode:
        print(result.stderr.decode(errors="replace")[:500])
        if b"device offline" in result.stderr and (args[:2] in (
            ("shell", "uiautomator"), ("exec-out", "screencap")
        ) or (args[0] == "shell" and str(args[1]).startswith("dumpsys"))):
            print("Waiting for the emulator before repeating a read")
            subprocess.run([*client, "wait-for-device"], timeout=45, check=True)
            return subprocess.check_output(command, timeout=90)
        result.check_returncode()
    return result.stdout


def shell(*args):
    return adb("shell", *args).decode().strip()


def screen(name):
    (proof / (name + ".png")).write_bytes(adb("exec-out", "screencap", "-p"))


def nodes():
    path = "/sdcard/qwen-window.xml"
    for attempt in range(3):
        try:
            status = shell("uiautomator", "dump", path)
            break
        except subprocess.CalledProcessError as exc:
            if exc.returncode != 137 or attempt == 2:
                raise
            print("Android killed the UI inspector. Re-read the same window without input.")
            time.sleep(1)
    if "dumped" not in status:
        return []
    xml = adb("exec-out", "cat", path)
    (proof / "last-window.xml").write_bytes(xml)
    return [item.attrib for item in ElementTree.fromstring(xml).iter("node")]


def wait_for(description, find, timeout=45):
    deadline = time.monotonic() + timeout
    seen = []
    while time.monotonic() < deadline:
        seen = nodes()
        match = find(seen)
        if match:
            return match
        time.sleep(0.3)
    print("Visible", [(n["text"], n["resource-id"]) for n in seen if n["text"]])
    raise AssertionError("Missing " + description)


def button(items, *labels):
    return next((n for n in items if n["enabled"] == "true" and
                 any(n[key].casefold() in labels for key in ("text", "content-desc"))), None)


def tap(node):
    l, t, r, b = map(int, re.findall(r"-?\d+", node["bounds"]))
    shell("input", "tap", (l + r) // 2, (t + b) // 2)


def hide_keyboard():
    status = shell("dumpsys input_method | grep -E 'mInputShown=|mIsInputViewShown=|mImeWindowVis=' || true")
    visible = re.search(r"\b(?:mInputShown|mIsInputViewShown)=true\b|mImeWindowVis=(?:0x)?3\b", status)
    print("Keyboard", "visible" if visible else "hidden")
    if visible:
        shell("input", "keyevent", "KEYCODE_BACK")
        time.sleep(0.7)


def launch(source):
    apk = source + "/packages/mobile-shell/app/build/outputs/apk/debug/app-debug.apk"
    print("Installing", source, hashlib.sha256(Path(apk).read_bytes()).hexdigest())
    assert b"Success" in adb("install", "-r", "-t", apk)
    print(shell("am", "start", "-W", "-n", APP + "/.MainActivity"))
    if source == "base":
        tap(wait_for("add", lambda a: button(a, "add connection")))
        for i, value in enumerate(("Probe", URL)):
            fields = wait_for("fields", lambda a: [n for n in a if n["class"].endswith(".EditText")])
            tap(fields[i])
            shell("input", "text", value)
            time.sleep(0.8)
            hide_keyboard()
            assert any(n["text"] == value for n in nodes()), "Check profile field " + str(i)
        tap(wait_for("save profile", lambda a: button(a, "save")))
    connect = wait_for("connection", lambda a: button(a, "connect", "connect to probe") or not results.empty())
    if connect is not True:
        tap(connect)
    ready = results.get(timeout=40)
    assert ready.get("ready") and ready["bridge"] == (source == "head"), ready
    screen(source)


def start(task, name, size, text=None):
    assert requests.empty() and results.empty()
    requests.put(dict(id=task, name=name, size=size, text=text))


def expect(task, saved, size, error=None):
    result = results.get(timeout=60)
    assert result == dict(id=task, saved=saved, size=size, error=error), result


def has_picker(items):
    return any(n["package"].endswith(".documentsui") for n in items)


def picker(name, label):
    def find(items):
        if not results.empty():
            raise AssertionError(("Ended before system picker", results.get_nowait()))
        if has_picker(items) and any(n["text"] == name for n in items):
            return button(items, "save")
    # DocumentsUI owns Back. Sending it here can cancel the whole request.
    action = wait_for("system picker for " + name, find, 75)
    print(label, "picker", action["package"], name)
    screen(label)
    return action


def no_file():
    visible = wait_for("app returns to the foreground",
                       lambda a: a if any(n["package"] == APP for n in a) else None)
    assert not has_picker(visible)
    assert not any(name.lower().startswith("qwen-") for name in shell("ls", "-1", "/sdcard/Download/").splitlines())


def saved(task, name, size, text=None):
    start(task, name, size, text)
    action = picker(name, task)
    if task == "empty":
        time.sleep(32)
        assert has_picker(nodes()) and results.empty()
        print("Picker remains open past the 30-second transfer timeout")
    tap(action)
    expect(task, 1, size)
    raw = adb("exec-out", "cat", "/sdcard/Download/" + name)
    expected = text.encode() if text else (bytes(range(251)) * (1 + size // 251))[:size]
    assert len(raw) == size and raw == expected, (name, size, len(raw))
    print("PASS", task, len(raw), hashlib.sha256(raw).hexdigest())


def run():
    assert "1" in (shell("getprop", "ro.kernel.qemu"), shell("getprop", "ro.boot.qemu"))
    assert shell("getprop", "ro.build.version.sdk") == "36"
    adb("reverse", "tcp:8870", "tcp:8870")
    shell("input", "keyevent", "KEYCODE_WAKEUP")
    shell("wm", "dismiss-keyguard")
    shell("settings", "put", "secure", "show_ime_with_hard_keyboard", "0")
    launch("base")
    start("control", BINARY, SIZE)
    expect("control", 1, SIZE)
    time.sleep(2)
    no_file()
    print("CONTROL browser fallback completed, no native output on the merged base")
    shell("am", "force-stop", APP)
    launch("head")
    start("cancel", BINARY, SIZE)
    picker(BINARY, "cancel")
    for _ in range(2):
        shell("input", "keyevent", "KEYCODE_BACK")
        time.sleep(1)
        if not results.empty() or not has_picker(nodes()):
            break
    expect("cancel", 0, SIZE)
    no_file()
    print("PASS cancel without success callback or output")
    start("overflow", "qwen-over.bin", LIMIT + 1)
    expect("overflow", 0, LIMIT + 1, "Android downloads are limited to 16 MiB. Use a browser for this file.")
    no_file()
    print("PASS oversized input rejected without picker or output")
    saved("retry", BINARY, SIZE)
    saved("limit", "qwen-boundary.bin", LIMIT)
    saved("empty", "qwen-empty.bin", 0)
    text = "Qwen · 保存文件 · Привет\n"
    saved("utf8", "qwen-note.txt", len(text.encode()), text)
    assert sorted(n for n in shell("ls", "-1", "/sdcard/Download/").splitlines() if n.startswith("qwen-")) == sorted([BINARY, "qwen-boundary.bin", "qwen-note.txt", "qwen-empty.bin"])
    screen("complete")
    print("PASS 6 cases and negative control")


if __name__ == "__main__":
    proof.mkdir(exist_ok=True)
    with ThreadingHTTPServer(("127.0.0.1", 8870), Loopback) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            run()
        except Exception:
            screen("failed")
            print("Focused", [x for x in shell("dumpsys", "window", "windows").splitlines() if "CurrentFocus" in x])
            print("Visible text", [n["text"] for n in nodes() if n["text"]])
            raise
        finally:
            server.shutdown()
