# Qwen Code checks

I run these checks on Linux against pinned public commits. Each workflow has read-only repository access. I use test fixtures for the browser and Android runs.

| Pull request | Checks |
| --- | --- |
| [#22606 · Preview WebSocket](https://github.com/QwenLM/qwen-code/pull/22606) | [Handshake and proxy routes](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/preview.yml) · [Chromium and WebKit comparison](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/shadow.yml) |
| [#22593 · Mobile folder picker](https://github.com/QwenLM/qwen-code/pull/22593) | [Workspace scenarios](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/workspace.yml) · [Full suite and CLI bundle](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/full-shell.yml) · [Button bounds after rotation](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/geometry.yml) · [Folder controls](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/runs/52164628797/job/161305302708) · [Screenshots](evidence/22593) |
| [#12130 · Android downloads](https://github.com/QwenLM/qwen-code/pull/12130) | [API 26 and 36, JVM and Web Shell](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/downloads.yml) · [Failed writes and retries](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/retry.yml) · [DOCX clicks](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/runs/52164628797/job/161305303102) · [Size limits on API 36](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/runs/52165013081/job/161306530109) |
| [#17060 · Workflow approvals](https://github.com/QwenLM/qwen-code/pull/17060) | [CLI build and dialog tests](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/cli.yml) · [Agent and workflow requests with the same call ID](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/approvals.yml) |
| [#15868 · Review probes](https://github.com/QwenLM/qwen-code/pull/15868) | [Verdict, isolation and guest tests](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/runs/52173283003/job/161333176207) · [Build, types and lint](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/runs/52173283003/job/161333175674) · [Nine negative controls](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/runs/52174331100/job/161336624609) |

I also test candidate commits here before updating a PR. To match a run to a PR, check the Qwen source SHA in its workflow. The commit shown at the top of the run belongs to this repo.

### Preview connection control

I run `node /path/to/qwen-webshell-validation/.github/dec27/upgrade.mjs` from a built `packages/web-shell` with Chromium installed and `NODE_ENV=development`. I test a real Vite connection, then return HTTP 200 instead of 101 for the upgrade. The browser allows both attempts under the same policy. Only the working server sends the `connected` frame.

### Download and folder controls

I run the [Web Shell tests](.github/workflows/interaction-controls.yml) with extra assertions in the test files. The [Android check](.github/workflows/download-boundaries.yml) uses the existing 16 MiB test and a separate case for a missing size. Each negative control has to fail at the expected assertion. I restore the source files before the job ends.

### Review probes

I ran 222 tests on `e6345e8c`. The real vfkit test needs an Apple Silicon Mac, so it was skipped on Linux. I used a fixture to exercise the guest bridge.

I checked eight regressions against the previous classifier and guest stub. I also removed the baseline reason to make sure the ninth test caught it. The first run missed two quoted Vitest titles. I fixed the selector and reran just the [controls](probes/verdict_controls.py).
