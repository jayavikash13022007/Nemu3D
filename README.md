# Nemu3D

Research demonstration that displays DICOM radiographs and classifies body part using the downloaded local ONNX model, then highlights corresponding meshes on the bundled Z-Anatomy reference model. It is not a clinical diagnostic tool and does not reconstruct patient-specific anatomy from a 2D X-ray.

## Run locally

Requirements: Windows or another Python environment, Node.js, and the project `.venv` (or Python 3.10+).

```powershell
# Backend, from the project root
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.venv\Scripts\python.exe -m uvicorn backend.api:app --reload --host 127.0.0.1 --port 8001

# Frontend, in another terminal
cd frontend
npm install
npm run dev
```

Open the Vite URL (normally http://localhost:5173), upload a `.dcm` file, inspect the rendered image and metadata, then select **Generate 3D Representation**. The original file stays in the browser and is sent unchanged for preview and analysis. Backend uploads are held in memory; the app does not retain them.

### X-ray measurements

The X-ray viewer has a compact Insert and Properties interface, plus Pan and Select modes, distance and three-point angle tools, rectangle and ellipse ROIs, freehand marks, and draggable text boxes. Create a text box by dragging with Text Box selected; it immediately enters inline editing, and double-click edits existing text. Annotation positions and dimensions are stored in original image pixels, and the SVG overlay shares the X-ray image's transform. Text, labels, lines, ROI boundaries, and visible markers therefore scale with zoom; selection hit areas and resize handles stay screen-friendly. Font properties are stored unchanged and converted to image-space rendering units, so zoom does not rewrite formatting. The Properties tab edits defaults when nothing is selected and edits only the selected annotation otherwise. Annotation rows show distinct M/A/R/E/T IDs, type, value, edit, visibility, and delete actions. IDs are not printed in image labels. The toolbar provides undo/redo, CSV/JSON export, JSON import, and annotated PNG export. Clear All asks for confirmation. JSON version 2 stores annotation geometry and individual styles; imported annotations require matching image dimensions. Annotations stay in the current session unless exported; they are never written into the original DICOM.

Measurements use valid DICOM Pixel Spacing `(0028,0030)` as row spacing then column spacing. Distance and ROI calculations preserve anisotropic spacing and use original image coordinates. Imager Pixel Spacing `(0018,1164)` and Nominal Scanned Pixel Spacing `(0018,2010)` are shown as calibration context but are not treated as patient-plane calibration by themselves. The viewer reports resolution, row/column spacing, calibration source, status, and units. If patient-plane spacing is unavailable, results are shown in pixels; an optional manual calibration can be set from a selected distance and known length, and is labeled as manual. Pixel Aspect Ratio `(0028,0034)`, Rows, Columns, Image Orientation Patient, and Image Position Patient are also exposed. Even Pixel Spacing based X-ray measurements can be affected by magnification and acquisition geometry.

## Start with the Windows executable

Double-click `Nemu3D.exe` in the project folder. Keep the project folders and files next to it; the model, mapping, frontend, and skeleton are loaded from those folders. A small controller window shows startup progress, and the app opens at http://127.0.0.1:5173 when both services are ready. On first launch, missing Python packages or frontend packages are installed automatically. Python 3.10+ and Node.js/npm must be installed on the computer.

Use **Stop services and close** in the controller window (or close that window) when finished. It stops both local services. Closing the browser tab alone leaves them running while the controller is open. The launcher writes startup details to the `logs` folder. Use `build_launcher.ps1` to rebuild the EXE after changing the launcher.

## Implementation

- `backend/dicom_processor.py`: pydicom parsing, rescale, DICOM windowing or robust fallback, MONOCHROME1 handling and PNG rendering.
- `backend/classifier.py`: local `models/xray-bodypart-classifier/model.onnx` inference with the repository's exact 224-pixel RGB/ImageNet preprocessing.
- `backend/anatomical_mapper.py` and `config/anatomy_mapping.json`: classifier classes map to exact Three.js node names from the Blender export inventory. Unknown laterality keeps all available corresponding structures highlighted and reports one-sided source coverage.
- `assets/z-anatomy/skeleton.glb` and `mesh_inventory.json`: GLB and inventory from the original Blender `1:Skeletal system` collection only. The local API serves the GLB to the Three.js viewer.
- `frontend/src`: React/TypeScript interface and Three.js viewer. It loads the skeletal collection GLB, selects mapped object names, preserves original materials, and computes camera focus from loaded mesh bounds.
- `frontend/src/measurements.ts` and `MeasurementOverlay.tsx`: DICOM calibration interpretation, image-coordinate measurement calculations, editable SVG annotations, measurement panel, and exports.
- `xray files.zip`: untouched input collection; the app does not extract or alter the archive.

Run the requested basic checks with:

```powershell
.venv\Scripts\python.exe -m unittest backend.test_pipeline
cd frontend; npm run build
```

## Model and asset attribution

The classifier is `emon5122/xray-bodypart-classifier`, ConvNeXt-Tiny ONNX, Apache License 2.0. Attribution requested by the author: Istiak Hassan Emon, “X-Ray Body-Part Classifier (ConvNeXt-Tiny)”, 2026, https://huggingface.co/emon5122/xray-bodypart-classifier. The model author states it is not for clinical use.

The Z-Anatomy asset is a mixed and modified Blender scene incorporating BodyParts3D. Its bundled license requests attribution as: **“BodyParts3D, © The Database Center for Life Science licensed under CC Attribution-Share Alike 2.1 Japan”, mixed and modified by “Z-anatomy.com”.** Derivatives of that data are subject to the stated share-alike license; consult `assets/Licence.txt` for the full terms and contact requirements. The web-exported GLB is a derivative asset.

## Known limits

The source classifier has 33 body-part classes, including hierarchical/overlapping categories. Confidence is a model probability, not a clinical reliability measure. No laterality classifier is bundled; laterality remains unknown. The source skeletal collection does not contain left-side shoulder, humerus, radius, ulna, or hand meshes. For those classes, the viewer highlights the available right-side meshes and warns that the counterpart is absent; it does not synthesize a mirror. Camera projection hints use DICOM metadata only and do not reconstruct patient anatomy. The exported collection has 436 nonempty mesh objects and is about 8 MB; one empty Blender mesh object is recorded but has no geometry to export.
