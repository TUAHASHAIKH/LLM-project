"""Convert the chat model to ONNX for the in-browser Space (Transformers.js).

Run in a separate environment, because optimum-onnx needs transformers 4.x:
    python -m venv onnxenv
    onnxenv/Scripts/pip install "optimum-onnx[onnxruntime]" onnx_ir torch --extra-index-url https://download.pytorch.org/whl/cpu
    onnxenv/Scripts/python hub/export_onnx.py work_dir

Three things we learned the hard way:
1. The model was saved by transformers 5, which keeps rope_theta inside `rope_parameters`.
   Transformers 4 does not look there and silently falls back to rope_theta=10000 (the
   model uses 1,000,000), which garbles the output. We copy it back to the top level.
2. Every quantization we tried changes some greedy answers of this small model:
   dynamic int8 (also per channel) and 4-bit weights. 8-bit weight-only MatMulNBits
   matches fp32 exactly, but onnxruntime-web cannot load it (it fails with a bare
   numeric error), so the browser gets 4-bit weight-only MatMulNBits, block size 32
   (850 MB). A 16-bit version would be closer but needs more RAM to convert than we had.
3. With about 6 GB of free RAM, saving a 2.5 GB graph in one piece fails; save with
   external data first, then merge (the 4-bit model is under protobuf's 2 GB limit).
"""
import json
import os
import subprocess
import sys

import onnx
from huggingface_hub import snapshot_download
from onnxruntime.quantization.matmul_nbits_quantizer import MatMulNBitsQuantizer

work = sys.argv[1]
src = snapshot_download("tuahashaikh/qwen2.5-0.5b-urdu-en-chat", local_dir=f"{work}/hf",
                        allow_patterns=["config.json", "generation_config.json", "model.safetensors"])
cfg = json.load(open(f"{src}/config.json"))
if "rope_parameters" in cfg:
    cfg["rope_theta"] = cfg.pop("rope_parameters")["rope_theta"]
json.dump(cfg, open(f"{src}/config.json", "w"), indent=2)

subprocess.run([os.path.join(os.path.dirname(sys.executable), "optimum-cli"), "export", "onnx",
                "--model", src, "--task", "text-generation-with-past", "--no-post-process", f"{work}/fp32"])
# (a memory error in optimum's final validation step is harmless; model.onnx is already written)

q = MatMulNBitsQuantizer(onnx.load(f"{work}/fp32/model.onnx"), bits=4, block_size=32, is_symmetric=True)
q.process()
os.makedirs(f"{work}/q4", exist_ok=True)
q.model.save_model_to_file(f"{work}/q4/model.onnx", use_external_data_format=True)
os.makedirs(f"{work}/out", exist_ok=True)
onnx.save_model(onnx.load(f"{work}/q4/model.onnx"), f"{work}/out/model_q4.onnx")
print(f"done: upload {work}/out/model_q4.onnx to the model repo as onnx/model_q4.onnx")
