from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
from .dicom_processor import parse_dicom
from .classifier import predict
from .anatomical_mapper import map_anatomy
from .orientation_estimator import estimate_orientation
from .laterality_estimator import estimate_laterality

app = FastAPI(title="Nemu3D API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_methods=["*"], allow_headers=["*"])

SKELETON_GLB = Path(__file__).resolve().parents[1] / "assets" / "z-anatomy" / "skeleton.glb"
SKELETON_INVENTORY = SKELETON_GLB.with_name("mesh_inventory.json")

@app.get("/api/skeleton.glb")
def get_skeleton():
    if not SKELETON_GLB.is_file():
        raise HTTPException(503, "Z-Anatomy skeletal model is missing. Rebuild it from assets/Z-Anatomy.blend.")
    return FileResponse(SKELETON_GLB, media_type="model/gltf-binary", filename="skeleton.glb")

@app.get("/api/skeleton-inventory")
def get_skeleton_inventory():
    if not SKELETON_INVENTORY.is_file():
        raise HTTPException(503, "Z-Anatomy mesh inventory is missing.")
    return FileResponse(SKELETON_INVENTORY, media_type="application/json", filename="mesh_inventory.json")

async def decode(file: UploadFile):
    if not file.filename.lower().endswith(".dcm"):
        raise HTTPException(400, "Upload a .dcm file.")
    raw = await file.read()
    if not raw or len(raw) > 100 * 1024 * 1024: raise HTTPException(400, "File is empty or exceeds the 100 MB limit.")
    try: return parse_dicom(raw)
    except ValueError as exc: raise HTTPException(422, str(exc))

@app.post("/api/preview")
async def preview(file: UploadFile = File(...)):
    metadata, image, _ = await decode(file)
    return {"metadata": metadata, "image": image}

@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...)):
    metadata, image_data, image = await decode(file)
    try: result = predict(image)
    except Exception as exc: raise HTTPException(500, f"Model inference failed: {exc}")
    laterality = estimate_laterality(metadata)
    result["laterality"] = laterality["value"]
    result["laterality_source"] = laterality["source"]
    result["mapping"] = map_anatomy(result["label"], result["laterality"])
    result["metadata"] = metadata
    result["orientation"] = estimate_orientation(metadata)
    return result

@app.get("/api/health")
def health(): return {"status": "ready", "model": "local ONNX ConvNeXt-Tiny", "classes": 33}
