---
title: Urdu–English Chat
emoji: 💬
colorFrom: green
colorTo: indigo
sdk: static
app_file: index.html
pinned: false
license: apache-2.0
short_description: Bilingual Urdu–English chat that runs in your browser
custom_headers:
  cross-origin-embedder-policy: credentialless
  cross-origin-opener-policy: same-origin
  cross-origin-resource-policy: cross-origin
models:
- tuahashaikh/qwen2.5-0.5b-urdu-en-chat
---

Chat demo for [qwen2.5-0.5b-urdu-en-chat](https://huggingface.co/tuahashaikh/qwen2.5-0.5b-urdu-en-chat),
a semester project for the LLMs course at NUST, Islamabad. The model runs in the browser with
[Transformers.js](https://huggingface.co/docs/transformers.js) (4-bit ONNX weights, about 850 MB).
Code and report: [github.com/TUAHASHAIKH/LLM-project](https://github.com/TUAHASHAIKH/LLM-project).
