"""Reproduce the two notification E2E mismatches on Qwen Code #16629 in jsdom."""

from pathlib import Path
import re
import subprocess


SHELL = Path("source/packages/web-shell")
TEST = Path("client/components/messages/BrowserNotificationControl.test.tsx")
HEAD = "aaa09c3297925916fd9e8c7c81f33f7493be4b61"


def extract_expectations(spec):
    # Keep the actual navigator callback, text branch and guide selection.
    # Collect the requested text instead of waiting for a Playwright timeout.
    start = spec.index("const clientOperatingSystem = await page.evaluate(")
    end = spec.index("await waitForAnimations(page);", start)
    branch = spec[start:end].replace("await page.evaluate(", "evaluateNavigator(")
    branch, count = re.subn(
        r"await expect\(help\)\.toContainText\(\s*('[^']+'),\s*\);",
        r"requiredText.push(\1);",
        branch,
    )
    if count != 2:
        raise ValueError("Expected both notification help text branches")
    guides = spec[
        spec.index("const systems =", end) : spec.index(
            "for (const system of systems)", end
        )
    ]
    return branch + guides


PROBE = r"""
function e2eRequirements() {
  const evaluateNavigator = (read: () => string) => read();
  const requiredText: string[] = [];
  // E2E_REQUIREMENTS
  expect(requiredText).toHaveLength(1);
  return { os: clientOperatingSystem, text: requiredText[0], systems };
}

const macUA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15';
const iosHelp = 'On iPhone and iPad, add this app to your Home Screen and open it from there to receive web push notifications.';
const otherHelp = 'Your browser or operating system is not recognized. Check the browser site permission and the system notification settings for this device.';
const systemHelp = 'If no reminders appear, follow the steps below to check system notifications.';

it.each([
  ['iPhone', 'iPhone', 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X)', 5, 'ios', 'other'],
  ['iPad desktop mode', 'MacIntel', macUA, 5, 'ios', 'macos'],
  ['Android', 'Linux armv8l', 'Mozilla/5.0 (Linux; Android 14; Pixel 8)', 5, 'other', 'other'],
  ['Mac', 'MacIntel', macUA, 0, 'macos', 'macos'],
  ['Windows', 'Win32', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)', 0, 'windows', 'windows'],
  ['Linux', 'Linux x86_64', 'Mozilla/5.0 (X11; Linux x86_64)', 0, 'other', 'other'],
] as const)('compares popup and E2E requirements on %s', (device, platform, userAgent, maxTouchPoints, actualOS, e2eOS) => {
  // jsdom can omit maxTouchPoints. Restore all original navigator descriptors.
  const properties = { platform, userAgent, maxTouchPoints };
  const original: PropertyDescriptorMap = Object.getOwnPropertyDescriptors(navigator);
  try {
    for (const [key, value] of Object.entries(properties)) {
      Object.defineProperty(navigator, key, { configurable: true, value });
    }
    const required = e2eRequirements();
    expect(detectClientOperatingSystem()).toBe(actualOS);
    expect(required.os).toBe(e2eOS);
    render();
    hover();
    const help = document.querySelector(popup)!;
    const text = help.textContent!;
    const summaries = Array.from(help.querySelectorAll('details summary'), el => el.textContent!.trim());
    const guides = { macos: ['macOS'], windows: ['Windows'], ios: [], other: [] };
    expect(summaries).toEqual(guides[actualOS]);
    expect(required.systems).toEqual(guides[e2eOS]);
    expect(text.includes(iosHelp)).toBe(actualOS === 'ios');
    expect(text.includes(otherHelp)).toBe(actualOS === 'other');
    expect(text.includes(systemHelp)).toBe(actualOS !== 'other');
    expect(required.text).toBe(e2eOS === 'other' ? otherHelp.split('. ')[0] + '.' : systemHelp);
    const missingText = !text.includes(required.text);
    const missingGuides = required.systems.filter(label => !summaries.includes(label));
    console.log(JSON.stringify({ device, actualOS, required, text, summaries, missingText, missingGuides }));
    expect(missingText).toBe(device === 'iPhone');
    expect(missingGuides).toEqual(device === 'iPad desktop mode' ? ['macOS'] : []);
  } finally {
    for (const key of Object.keys(properties)) {
      if (Object.hasOwn(original, key)) Object.defineProperty(navigator, key, original[key]);
      else Reflect.deleteProperty(navigator, key);
    }
  }
});
"""


def main():
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=SHELL, text=True
    ).strip()
    if head != HEAD:
        raise ValueError(f"Expected {HEAD}, found {head}")
    spec = SHELL / "client/e2e/web-shell.browser-notifications.spec.ts"
    extra = PROBE.replace(
        "// E2E_REQUIREMENTS", extract_expectations(spec.read_text(encoding="utf-8"))
    )
    path = SHELL / TEST
    original = path.read_bytes()
    try:
        path.write_bytes(original + extra.encode())
        subprocess.run(
            [
                "corepack",
                "pnpm",
                "exec",
                "vitest",
                "run",
                str(TEST),
                "--reporter=verbose",
            ],
            cwd=SHELL,
            check=True,
        )
    finally:
        path.write_bytes(original)


if __name__ == "__main__":
    main()
