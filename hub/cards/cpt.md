---
license: apache-2.0
language:
- ur
- en
base_model: Qwen/Qwen2.5-0.5B
pipeline_tag: text-generation
library_name: transformers
tags:
- urdu
- qwen2
- lora
- continued-pretraining
---

# Qwen2.5-0.5B Urdu (continued pretraining)

[Qwen/Qwen2.5-0.5B](https://huggingface.co/Qwen/Qwen2.5-0.5B) after LoRA continued pretraining on
15M tokens: **70% Urdu** web text and **30% English** Wikipedia, which was mixed in as replay so the model
keeps its English. The adapter was merged into the weights.

**This is a base model, not a chat model.** It continues text; it does not follow instructions.
For the chat model built on top of it, see
[qwen2.5-0.5b-urdu-en-chat](https://huggingface.co/tuahashaikh/qwen2.5-0.5b-urdu-en-chat).

This was a semester project for the LLMs course at NUST, Islamabad, by Muhammad Tuaha,
Muhammad Hamza Faisal, Muhammad Shahzaib and Hassam Ali.
Code and report: [github.com/TUAHASHAIKH/LLM-project](https://github.com/TUAHASHAIKH/LLM-project).

## Usage

```python
from transformers import AutoModelForCausalLM, AutoTokenizer

repo = "tuahashaikh/qwen2.5-0.5b-urdu-cpt"
tok = AutoTokenizer.from_pretrained(repo)
model = AutoModelForCausalLM.from_pretrained(repo)

ids = tok("پاکستان ایک خوبصورت ملک ہے جہاں", return_tensors="pt").input_ids
out = model.generate(ids, max_new_tokens=80, do_sample=True, temperature=0.7, top_p=0.9)
print(tok.decode(out[0], skip_special_tokens=True))
```

## Training

- **Data:** 15M tokens, packed into 1024-token sequences. The Urdu part is a cleaned, MinHash-deduplicated
  web crawl from an earlier course assignment and is not released. The English part is from Wikipedia.
- **LoRA:** r=64, alpha=128, dropout 0.05, on all seven attention and MLP projections (35.2M trainable
  parameters, 7.1%). Embeddings stayed frozen.
- **Schedule:** 1 epoch, 459 steps, learning rate 2e-4 with cosine decay, effective batch 32 sequences, fp16 on a Kaggle T4.

## Urdu share in the mix

We trained three mixes with the same 15M-token budget. This repo is the 70% mix, which we chose
as the starting point for fine-tuning because it trades Urdu gains against English loss best.

Perplexity on held-out text (lower is better):

| Model | Urdu | English |
|---|---|---|
| Qwen2.5-0.5B (base) | 13.39 | 13.04 |
| 50% Urdu | 6.12 | 11.56 |
| **70% Urdu (this model)** | **5.79** | **11.84** |
| 90% Urdu | 5.53 | 12.33 |

More Urdu gives lower Urdu perplexity and higher English perplexity, but all three mixes beat the base
model on both languages. English perplexity improves too, probably because of the Wikipedia replay.

## Limitations
The model learned Urdu grammar and style, but 15M tokens add little factual knowledge. A 0.5B model
also makes things up often, so treat the text it generates as fluent, not as true.

## License
Apache 2.0, as for the base model.
