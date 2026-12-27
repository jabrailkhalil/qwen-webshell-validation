# Qwen Code checks

I run these checks on Linux against pinned public commits. Each workflow has read-only repository access. I use test fixtures for the browser and Android runs.

| Pull request | Checks |
| --- | --- |
| [#22606 · Preview WebSocket](https://github.com/QwenLM/qwen-code/pull/22606) | [Handshake and proxy routes](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/preview.yml) · [Chromium and WebKit comparison](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/shadow.yml) |
| [#22593 · Mobile folder picker](https://github.com/QwenLM/qwen-code/pull/22593) | [Workspace scenarios](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/workspace.yml) · [Full suite and CLI bundle](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/full-shell.yml) · [Button bounds after rotation](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/geometry.yml) |
| [#12130 · Android downloads](https://github.com/QwenLM/qwen-code/pull/12130) | [API 26 and 36, JVM and Web Shell](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/downloads.yml) · [Failed writes and retries](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/retry.yml) |
| [#17060 · Workflow approvals](https://github.com/QwenLM/qwen-code/pull/17060) | [CLI build and dialog tests](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/cli.yml) |
| [#15868 · Review probes](https://github.com/QwenLM/qwen-code/pull/15868) | [CLI build and reporter tests](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/cli.yml) · [Process isolation](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/boxed.yml) |

I also test candidate commits here before updating a PR. To match a run to a PR, check the Qwen source SHA in its workflow. The commit shown at the top of the run belongs to this repo.
