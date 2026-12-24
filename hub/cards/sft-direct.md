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
- bilingual
- qwen2
- lora
- instruction-tuning
datasets:
- large-traversaal/urdu-instruct
- CohereLabs/aya_dataset
- yahma/alpaca-cleaned
---

# Qwen2.5-0.5B Urdu–English Chat (direct SFT baseline)

This is the **comparison model** for our project. It is
[Qwen/Qwen2.5-0.5B](https://huggingface.co/Qwen/Qwen2.5-0.5B) fine-tuned directly on
about 29.5k Urdu and English instructions, **with no Urdu continued pretraining first**.
We trained it to measure how much continued pretraining helps. For the main model, use
[qwen2.5-0.5b-urdu-en-chat](https://huggingface.co/tuahashaikh/qwen2.5-0.5b-urdu-en-chat).

The LoRA adapter was merged, so this repo is a plain `transformers` model.

This was a semester project for the LLMs course at NUST, Islamabad, by Muhammad Tuaha,
Muhammad Hamza Faisal, Muhammad Shahzaib and Hassam Ali.
Code, report and evaluation outputs: [github.com/TUAHASHAIKH/LLM-project](https://github.com/TUAHASHAIKH/LLM-project).

**Try it:** [Urdu–English Chat Space](https://huggingface.co/spaces/tuahashaikh/urdu-english-chat)

## Please read: what this model can and cannot do

This is a 0.5B-parameter research model and it **gets facts wrong often, especially in Urdu**.
Its Urdu is fluent in form, with correct grammar and vocabulary, but its content is often invented.
A model this small transfers little of what it knows in English to Urdu. Use it to study low-resource adaptation, not as a source of answers.

## Usage

```python
import re, torch
from transformers import AutoModelForCausalLM, AutoTokenizer

repo = "tuahashaikh/qwen2.5-0.5b-urdu-en-sft-direct"
tok = AutoTokenizer.from_pretrained(repo)
model = AutoModelForCausalLM.from_pretrained(repo, torch_dtype=torch.float32)

messages = [
    {"role": "system", "content": "You are a helpful bilingual assistant. Reply in the same "
     "language as the user (Urdu or English) unless asked to translate."},
    {"role": "user", "content": "اس جملے کا انگریزی میں ترجمہ کریں: آج موسم بہت خوشگوار ہے۔"},
]
ids = tok.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt")
out = model.generate(ids, max_new_tokens=200, do_sample=False, repetition_penalty=1.1,
                     eos_token_id=[tok.convert_tokens_to_ids("<|im_end|>"), tok.eos_token_id])
text = tok.decode(out[0, ids.shape[1]:], skip_special_tokens=True)

# Cut off end-of-answer junk (see "Known issue" below)
junk = re.compile(r"[\uac00-\ud7af\u4e00-\u9fff\u3040-\u30ff\u0e00-\u0e7f\ufffd]|FilterWhere|PostalCodes|_Parms|RowAtIndexPath")
m = junk.search(text)
print((text[:m.start()] if m else text).strip())
```

### Known issue: junk at the end of answers
The base model's `<|im_end|>` embedding is undertrained, and LoRA keeps embeddings frozen. So when an
answer is finished, the next-token distribution is nearly flat, and the model sometimes emits
stray tokens (Korean or Chinese characters, `U+FFFD`, or strings like `FilterWhere`) instead of stopping. Trim
the output at the first such token, as above. The project repo has a `StoppingCriteria` that does
this during generation (`src/utils/clean_output.py`).

## Training

Fine-tuning only: 29.5k examples (about half Urdu), 2 epochs (1,844 steps), learning rate 1e-4 with cosine
decay, effective batch 32. Same data and settings as the main model's fine-tuning stage.

LoRA r=64, alpha=128, dropout 0.05, on all seven attention and MLP projections
(35.2M trainable parameters, 7.1%). Trained in fp16 on a single Kaggle T4.

Fine-tuning data: [urdu-instruct](https://huggingface.co/datasets/large-traversaal/urdu-instruct),
the Urdu part of [Aya](https://huggingface.co/datasets/CohereLabs/aya_dataset), and
[alpaca-cleaned](https://huggingface.co/datasets/yahma/alpaca-cleaned) for English.

## Evaluation

**Perplexity** on held-out text (lower is better):

| Model | Urdu | English |
|---|---|---|
| Qwen2.5-0.5B (base) | 13.39 | 13.04 |
| Qwen2.5-0.5B-Instruct | 14.37 | 13.60 |
| **This model (SFT only)** | **9.65** | **13.92** |
| Main model (pretraining then SFT) | 6.45 | 12.71 |

**LLM-as-a-judge** (Gemini, 60 prompts: QA, summarization and translation in both languages, scored 1–10):

| Model | Overall | Urdu prompts | English prompts | Answers in the right language |
|---|---|---|---|---|
| Qwen2.5-0.5B (base) | 3.48 | 1.93 | 5.03 | 70% |
| Qwen2.5-0.5B-Instruct | 3.35 | 1.13 | 5.57 | 82% |
| **This model (SFT only)** | **4.23** | **4.33** | 4.13 | 97% |
| Main model (pretraining then SFT) | 4.30 | 3.83 | 4.77 | 98% |

Compared with the main model, this one has much higher Urdu perplexity, and it is slightly better on Urdu prompts
but worse on English ones, so the judge totals are close. Head to head, the main model won 17, tied 28 and
lost 15 of 60 prompts. Full analysis is in the report.

## License
Apache 2.0, as for the base model. The training datasets keep their own licenses.
