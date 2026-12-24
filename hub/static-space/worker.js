// Runs the model off the page's main thread, so the page stays responsive while it writes.
import { AutoTokenizer, AutoModelForCausalLM, StoppingCriteria, env }
  from "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3";

const SYSTEM = "You are a helpful bilingual assistant. Reply in the same language as the user (Urdu or English) unless asked to translate.";
// Qwen2.5-0.5B base never trained <|im_end|>, and LoRA kept the embeddings frozen, so at the end
// of an answer the model sometimes emits stray tokens instead of stopping: letters from other
// scripts (Korean, Chinese, Thai, Hebrew…), U+FFFD, or code identifiers. The first one marks the
// end. Here any letter outside Latin and Arabic script counts, which is broader than the Python
// version, because the 4-bit browser model drifts into more scripts. (U+FFFD is left out while
// streaming: it also shows up inside half-decoded characters.)
const JUNK_STREAM = /(?=\p{L})[^\p{Script=Latin}\p{Script=Arabic}]|FilterWhere|PostalCodes|_Parms|RowAtIndexPath/u;
const JUNK = new RegExp(JUNK_STREAM.source + "|\uFFFD", "u");
const trim = (t, re) => { const m = t.match(re); return (m ? t.slice(0, m.index) : t).trim(); };

let tokenizer, model, stopRequested = false;

// Called after every generated token: streams the text so far and stops at the first junk token
// (a TextStreamer only flushes at spaces, which junk runs like "FilterWhereukhala…" never contain).
class StreamAndStop extends StoppingCriteria {
  constructor(promptLen) { super(); this.promptLen = promptLen; }
  _call(inputIds) {
    return inputIds.map((ids) => {
      const text = tokenizer.decode(ids.slice(this.promptLen).map(Number), { skip_special_tokens: true });
      self.postMessage({ type: "partial", text: trim(text, JUNK_STREAM) });
      return stopRequested || JUNK_STREAM.test(text);
    });
  }
}

function chatml(history) {
  let s = `<|im_start|>system\n${SYSTEM}<|im_end|>\n`;
  for (const m of history) s += `<|im_start|>${m.role}\n${m.content}<|im_end|>\n`;
  return s + "<|im_start|>assistant\n";
}

self.onmessage = async ({ data }) => {
  try {
    if (data.type === "load") {
      if (data.local) { env.allowLocalModels = true; env.allowRemoteModels = false; env.localModelPath = data.local; }
      const files = {};
      const progress_callback = (p) => {
        if (p.status === "progress" && p.total) {
          files[p.file] = [p.loaded, p.total];
          const [l, t] = Object.values(files).reduce((a, [x, y]) => [a[0] + x, a[1] + y], [0, 0]);
          self.postMessage({ type: "progress", loaded: l, total: t });
        }
      };
      tokenizer = await AutoTokenizer.from_pretrained(data.model);
      model = await AutoModelForCausalLM.from_pretrained(data.model, { dtype: "q4", device: "wasm", progress_callback });
      self.postMessage({ type: "ready" });
    } else if (data.type === "generate") {
      stopRequested = false;
      const inputs = tokenizer(chatml(data.history), { add_special_tokens: false });
      const out = await model.generate({
        ...inputs, max_new_tokens: data.maxNewTokens ?? 150, do_sample: false, repetition_penalty: 1.1,
        eos_token_id: [151645, 151643],  // <|im_end|>, <|endoftext|>
        stopping_criteria: [new StreamAndStop(inputs.input_ids.dims[1])],
      });
      const ids = out.tolist()[0].slice(inputs.input_ids.dims[1]).map(Number);
      self.postMessage({ type: "done", text: trim(tokenizer.decode(ids, { skip_special_tokens: true }), JUNK) });
    } else if (data.type === "stop") {
      stopRequested = true;
    }
  } catch (err) {
    self.postMessage({ type: "error", message: String(err?.message ?? err) });
  }
};
