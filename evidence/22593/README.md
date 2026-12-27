# Add workspace after rotation

I opened the [folder picker](https://github.com/QwenLM/qwen-code/pull/22593) in Chromium 141 with one folder and rotated the viewport without reopening the dialog. The form scrolls to the path. Both actions stay fully visible.

| 393 × 852 | 852 × 393 |
| :---: | :---: |
| <img width="220" src="portrait.png" alt="The path, child folder and both actions in portrait"> | <img width="510" src="landscape.png" alt="The same path and child folder after rotation, above Cancel and Add this folder"> |

I used the [dialog component at `73ab9815`](https://github.com/jabrailkhalil/qwen-code/commit/73ab981511e3275527b1f134ad73b9935384373e) with simulated folder responses on Windows. The buttons measured 260 × 44 CSS pixels each in landscape.

I ran the [full workspace scenarios on Linux](https://github.com/jabrailkhalil/qwen-webshell-validation/actions/runs/52090904169) at `f3ed268a`. The only change after these captures was how the test measures list height. In WebKit with the iPhone 13 profile, the list measured 112 CSS pixels. I also checked that heights of 111.984375 and 111 both fall below the required minimum.
