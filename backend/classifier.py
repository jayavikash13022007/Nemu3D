from pathlib import Path
import numpy as np
import onnxruntime as ort
from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / "models" / "xray-bodypart-classifier"
CLASSES = [x.strip() for x in (ROOT / "classes.txt").read_text(encoding="utf-8").splitlines() if x.strip()]
MEAN = np.array([.485, .456, .406], dtype=np.float32)
STD = np.array([.229, .224, .225], dtype=np.float32)
SESSION = None

def get_session():
    global SESSION
    if SESSION is None:
        SESSION = ort.InferenceSession(str(ROOT / "model.onnx"), providers=["CPUExecutionProvider"])
    return SESSION

def predict(image: Image.Image):
    image = image.convert("RGB")
    w, h = image.size
    if min(w, h) < 32: raise ValueError("Image is too small for reliable classification.")
    scale = 224 / min(w, h)
    image = image.resize((round(w * scale), round(h * scale)), Image.Resampling.BILINEAR)
    w, h = image.size; left, top = (w - 224) // 2, (h - 224) // 2
    image = image.crop((left, top, left + 224, top + 224))
    x = np.asarray(image, dtype=np.float32) / 255.0
    x = ((x - MEAN) / STD).transpose(2, 0, 1)[None]
    probs = get_session().run(["probs"], {"images": np.ascontiguousarray(x)})[0][0]
    idx = int(np.argmax(probs)); confidence = float(probs[idx])
    return {"label": CLASSES[idx], "confidence": confidence, "lowConfidence": confidence < .35,
            "topPredictions": [{"label": CLASSES[int(i)], "confidence": float(probs[i])} for i in np.argsort(probs)[::-1][:5]],
            "laterality": "unknown", "view": "unknown"}
