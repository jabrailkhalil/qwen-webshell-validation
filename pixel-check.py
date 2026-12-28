"""Generate a separate Android mention-reopen spec from Qwen Code #20419."""

import hashlib
import subprocess
from pathlib import Path
from textwrap import indent


HEAD = "e048b645366fc22266cebcbc6f6b4caa0774dc89"
SPEC_BLOB = "3fc49c628932eb61933a26f4f59d629e9372cd82"


def build_spec(original: str) -> str:
    # Keep upstream's daemon, session, file list, panel and search checks.
    prefix = original[: original.index("// Mobile software-keyboard")]
    prefix += original[original.index("import { expect,") : original.index("const VIEWPORT_HEIGHT")]
    prefix = prefix.replace("isIosMobileProject, ", "")
    test = original[original.index("test('keyboard dismissal closes the mention panel") :]
    setup = test[test.index("async ({") : test.index("  // The iOS accessory bar")]
    reopen = test[test.index("  // Moving focus into the panel") :]
    search = "  await panel.getByRole('option',"
    if reopen.count(search) != 1:
        raise ValueError("Unexpected upstream search step")
    body = (
        "test(`R5-1 Insert @ after ${mode} @smoke`, "
        + setup.rstrip()
        + """
  await expect(textarea).toBeFocused();
  await expect(textarea).toHaveValue('@');
  const first = await textarea.inputValue();
  if (mode === 'Hide keyboard') {
    const hide = page.getByRole('button', { name: 'Hide keyboard', exact: true });
    await expect(hide).toBeVisible();
    await hide.tap();
  } else if (mode === 'element.blur') {
    await textarea.evaluate((element) => element.blur());
  }
  if (mode !== 'no dismissal') {
    await expect(textarea).not.toBeFocused();
    await expect(panel).toHaveCount(0);
  } else {
    await expect(textarea).toBeFocused();
    await expect(panel).toBeVisible();
  }
  const beforeSecondTap = await textarea.inputValue();
  expect(beforeSecondTap).toBe('@');
"""
        + reopen.replace(
            search,
            """  const second = await textarea.inputValue();
  console.log('R5-1 ' + JSON.stringify({
    project: testInfo.project.name, mode, first, beforeSecondTap, second,
  }));
""" + search,
        ).rstrip().removesuffix("});")
        + """  expect(second).toBe('@');
  await expect(textarea).toHaveValue('@');
});
"""
    )
    modes = "['no dismissal', 'element.blur', 'Hide keyboard']"
    return prefix + f"\nfor (const mode of {modes} as const) {{\n" + indent(body, "  ") + "}\n"


if __name__ == "__main__":
    source = Path("source")
    if (source / ".git").exists():
        actual = subprocess.check_output(
            ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
        ).strip()
        if actual != HEAD:
            raise SystemExit(f"Unexpected checkout {actual}, wanted {HEAD}")
    folder = source / "packages/web-shell/client/e2e"
    original = (folder / "web-shell.ios-keyboard-layout.mobile.spec.ts").read_bytes()
    blob = b"blob %d\0" % len(original) + original
    if hashlib.sha1(blob).hexdigest() != SPEC_BLOB:
        raise SystemExit("Unexpected upstream spec for #20419")
    target = folder / "pixel-check.mobile.spec.ts"
    target.write_text(build_spec(original.decode("utf-8")), encoding="utf-8")
    print(f"Generated {target} for {HEAD}")
