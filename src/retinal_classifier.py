"""Optional ONNX inference demo. Not a diagnostic or clinically validated model.

This portable wrapper follows the image preprocessor configuration supplied
with the pretrained MobileViT model. It is not connected to clinical reports.
"""
import argparse
import json
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "models" / "mithu-vit.onnx"
LABELS = [
    "No diabetic retinopathy",
    "Mild diabetic retinopathy",
    "Moderate diabetic retinopathy",
    "Severe diabetic retinopathy",
    "Proliferative diabetic retinopathy",
]


def preprocess(image_path):
    """Resize shortest edge, center crop, RGB to BGR, rescale, NCHW."""
    with Image.open(image_path) as source:
        image = source.convert("RGB")
        scale = 288 / min(image.size)
        width, height = (round(dimension * scale) for dimension in image.size)
        image = image.resize((width, height), Image.Resampling.BILINEAR)
        left, top = (width - 256) // 2, (height - 256) // 2
        image = image.crop((left, top, left + 256, top + 256))
        pixels = np.asarray(image, dtype=np.float32)[:, :, ::-1] / 255.0
    return np.ascontiguousarray(pixels.transpose(2, 0, 1)[None, ...])


@lru_cache(maxsize=1)
def session():
    if not MODEL.is_file():
        raise FileNotFoundError("Run uv run python scripts/prepare_model.py first.")
    import onnxruntime as ort
    return ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])


def predict(image_path):
    tensor = preprocess(image_path)
    runtime = session()
    start = time.perf_counter()
    logits = np.asarray(runtime.run(None, {"pixel_values": tensor})[0]).reshape(-1)
    elapsed_ms = (time.perf_counter() - start) * 1000
    if logits.size != len(LABELS) or not np.isfinite(logits).all():
        raise ValueError("Unexpected model output.")
    probabilities = np.exp(logits - np.max(logits))
    probabilities /= probabilities.sum()
    grade = int(np.argmax(probabilities))
    return {
        "model": "MobileViT-Small",
        "image": Path(image_path).name,
        "predicted_grade": grade,
        "screening_result": LABELS[grade],
        "confidence_percent": round(float(probabilities[grade] * 100), 2),
        "class_probabilities": {
            label: round(float(score * 100), 2)
            for label, score in zip(LABELS, probabilities)
        },
        "latency_ms": round(elapsed_ms, 2),
        "clinical_status": "Research demonstration only; uncalibrated model scores, not diagnostic certainty.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image_path", type=Path)
    args = parser.parse_args()
    print(json.dumps(predict(args.image_path), indent=2))
