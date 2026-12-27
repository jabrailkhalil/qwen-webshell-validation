# Qwen Code checks

I use this repo to test public [Qwen Code](https://github.com/QwenLM/qwen-code) commits on Linux. Each workflow pins its source revision and runs with read-only repository access. I use local test fixtures for the browser checks.

- [Preview WebSocket and proxy routes](https://github.com/QwenLM/qwen-code/pull/22606) &middot; [runs](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/preview.yml)
- [Mobile workspace picker](https://github.com/QwenLM/qwen-code/pull/22593) &middot; [runs](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/workspace.yml)
- [Android downloads](https://github.com/QwenLM/qwen-code/pull/12130) &middot; [runs](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/downloads.yml)
- [Workflow approvals](https://github.com/QwenLM/qwen-code/pull/17060) and [review probes](https://github.com/QwenLM/qwen-code/pull/15868) &middot; [runs](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/workflows/cli.yml)
