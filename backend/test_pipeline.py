import json
import struct
import unittest
import zipfile
from io import BytesIO
from pathlib import Path
import pydicom
from fastapi.testclient import TestClient

from backend.anatomical_mapper import map_anatomy
from backend.api import app
from backend.classifier import CLASSES, predict
from backend.dicom_processor import parse_dicom
from backend.orientation_estimator import estimate_orientation
from backend.laterality_estimator import estimate_laterality

ROOT = Path(__file__).resolve().parents[1]

class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        with zipfile.ZipFile(ROOT / "xray files.zip") as archive:
            name = next(n for n in archive.namelist() if n.lower().endswith(".dcm"))
            cls.raw = archive.read(name)
        cls.metadata, cls.preview, cls.image = parse_dicom(cls.raw)

    def test_dicom_pixels_and_metadata(self):
        self.assertEqual((self.image.width, self.image.height), (256, 256))
        self.assertEqual(self.metadata["photometric"], "MONOCHROME1")
        self.assertTrue(self.preview.startswith("data:image/png;base64,"))

    def test_dicom_spacing_and_geometry_tags_are_exposed(self):
        ds = pydicom.dcmread(BytesIO(self.raw))
        ds.PixelSpacing = ["0.5", "0.25"]
        ds.ImagerPixelSpacing = ["0.2", "0.2"]
        ds.NominalScannedPixelSpacing = ["0.3", "0.3"]
        ds.PixelAspectRatio = ["2", "1"]
        ds.ImageOrientationPatient = ["1", "0", "0", "0", "1", "0"]
        ds.ImagePositionPatient = ["10", "20", "30"]
        ds.DistanceSourceToDetector = "1000"
        ds.DistanceSourceToPatient = "800"
        output = BytesIO()
        ds.save_as(output, enforce_file_format=True)
        metadata, _, _ = parse_dicom(output.getvalue())
        self.assertEqual(metadata["pixelSpacing"], "[0.5, 0.25]")
        self.assertEqual(metadata["imagerPixelSpacing"], "[0.2, 0.2]")
        self.assertEqual(metadata["nominalScannedPixelSpacing"], "[0.3, 0.3]")
        self.assertEqual(metadata["pixelAspectRatio"], "[2, 1]")
        self.assertEqual(metadata["imageOrientationPatient"], "[1, 0, 0, 0, 1, 0]")
        self.assertEqual(metadata["imagePositionPatient"], "[10, 20, 30]")
        self.assertEqual(metadata["distanceSourceToDetector"], "1000")
        self.assertEqual(metadata["distanceSourceToPatient"], "800")

    def test_actual_classifier_output(self):
        result = predict(self.image)
        self.assertIn(result["label"], CLASSES)
        self.assertGreaterEqual(result["confidence"], 0)
        self.assertLessEqual(result["confidence"], 1)
        self.assertEqual(result["laterality"], "unknown")
        self.assertEqual(len(result["topPredictions"]), 5)

    def test_mapping_uses_exact_exported_mesh_names(self):
        inventory = json.loads((ROOT / "assets" / "z-anatomy" / "mesh_inventory.json").read_text(encoding="utf-8"))
        exported = {row["exported_mesh_name"] for row in inventory["meshes"] if row["export_success"]}
        mapping = map_anatomy("SHOULDER")
        self.assertEqual(mapping["status"], "mapped")
        self.assertGreater(len(mapping["mesh_names"]), 0)
        self.assertTrue(set(mapping["mesh_names"]).issubset(exported))
        self.assertTrue(all("scapula" in name.lower() or "clavicle" in name.lower() or "humerus" in name.lower() for name in mapping["mesh_names"]))
        self.assertEqual(map_anatomy("NOT_A_MODEL_CLASS")["status"], "unmatched")

    def test_unknown_laterality_maps_both_sides_and_known_side_filters(self):
        both = map_anatomy("FOOT", "unknown")["mesh_names"]
        left = map_anatomy("FOOT", "left")["mesh_names"]
        right = map_anatomy("FOOT", "right")["mesh_names"]
        self.assertGreater(len(both), len(left))
        self.assertEqual(set(left) | set(right), set(both))
        self.assertTrue(all(".r" not in n.lower() and not n.lower().startswith("right ") for n in left))

    def test_collection_side_limit_is_reported_without_faking_opposite_meshes(self):
        mapped = map_anatomy("SHOULDER")
        self.assertEqual(mapped["laterality"], "unknown")
        self.assertEqual(mapped["side_coverage"], ["right"])
        self.assertIsNotNone(mapped["side_warning"])
        self.assertTrue(all(name.endswith("r") or name.endswith("r027") or name.endswith("r009") or name.endswith("r029") for name in mapped["mesh_names"]))

    def test_export_is_only_source_skeletal_collection(self):
        path = ROOT / "assets" / "z-anatomy" / "skeleton.glb"
        raw = path.read_bytes()
        magic, version, total = struct.unpack_from("<4sII", raw, 0)
        self.assertEqual((magic, version, total), (b"glTF", 2, len(raw)))
        json_size, _ = struct.unpack_from("<I4s", raw, 12)
        gltf = json.loads(raw[20:20 + json_size].decode("utf-8"))
        mesh_names = {n.get("name", "") for n in gltf["nodes"] if "mesh" in n}
        inventory = json.loads((ROOT / "assets" / "z-anatomy" / "mesh_inventory.json").read_text(encoding="utf-8"))
        self.assertEqual(inventory["source_collection"], "1:Skeletal system")
        self.assertEqual(mesh_names, {r["gltf_node_name"] for r in inventory["meshes"] if r["export_success"]})
        exact_three_names = {r["exported_mesh_name"] for r in inventory["meshes"] if r["export_success"]}
        for label in CLASSES:
            mapping = map_anatomy(label)
            self.assertTrue(set(mapping["mesh_names"]).issubset(exact_three_names), label)
        self.assertFalse(any("muscle" in n.lower() or "ascending colon" in n.lower() for n in mesh_names))

    def test_orientation_does_not_guess_missing_projection(self):
        self.assertEqual(estimate_orientation({"viewPosition": "Unavailable"})["camera_hint"], "default")
        self.assertEqual(estimate_orientation({"viewPosition": "AP"})["camera_hint"], "front")

    def test_laterality_uses_only_explicit_dicom_tags(self):
        self.assertEqual(estimate_laterality({})["value"], "unknown")
        self.assertEqual(estimate_laterality({"imageLaterality": "L"})["value"], "left")
        self.assertEqual(estimate_laterality({"imageLaterality": "B"})["value"], "unknown")

    def test_http_preview_inference_mapping_and_model_asset(self):
        files = {"file": ("sample.dcm", self.raw, "application/dicom")}
        preview = self.client.post("/api/preview", files=files)
        self.assertEqual(preview.status_code, 200)
        self.assertTrue(preview.json()["image"].startswith("data:image/png;base64,"))
        analysis = self.client.post("/api/analyze", files=files)
        self.assertEqual(analysis.status_code, 200)
        self.assertIn(analysis.json()["label"], CLASSES)
        self.assertEqual(analysis.json()["laterality"], "unknown")
        model = self.client.get("/api/skeleton.glb")
        self.assertEqual(model.status_code, 200)
        self.assertEqual(model.content[:4], b"glTF")
        inventory = self.client.get("/api/skeleton-inventory")
        self.assertEqual(inventory.status_code, 200)
        self.assertEqual(inventory.json()["source_collection"], "1:Skeletal system")

if __name__ == "__main__":
    unittest.main()
