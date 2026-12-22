from io import BytesIO
import base64
import numpy as np
import pydicom
from PIL import Image


def parse_dicom(raw: bytes):
    try:
        ds = pydicom.dcmread(BytesIO(raw), force=False)
        pixels = ds.pixel_array.astype(np.float32)
    except Exception as exc:
        raise ValueError(f"Could not read DICOM pixel data: {exc}") from exc
    if pixels.ndim == 3:
        if getattr(ds, "SamplesPerPixel", 1) > 1:
            raise ValueError("Color DICOM images are not supported by this X-ray classifier.")
        pixels = pixels[0]
    if pixels.ndim != 2 or not np.isfinite(pixels).any():
        raise ValueError("Expected a single 2D DICOM image frame.")
    pixels = pixels * float(getattr(ds, "RescaleSlope", 1)) + float(getattr(ds, "RescaleIntercept", 0))
    center = getattr(ds, "WindowCenter", None)
    width = getattr(ds, "WindowWidth", None)
    if center is not None and width is not None:
        center = float(center[0] if hasattr(center, "__len__") else center)
        width = max(1.0, float(width[0] if hasattr(width, "__len__") else width))
        lo, hi = center - width / 2, center + width / 2
    else:
        finite = pixels[np.isfinite(pixels)]
        lo, hi = np.percentile(finite, [0.5, 99.5])
        if hi <= lo: hi = lo + 1
    gray = np.clip((pixels - lo) / (hi - lo), 0, 1)
    if getattr(ds, "PhotometricInterpretation", "MONOCHROME2") == "MONOCHROME1":
        gray = 1 - gray
    image = Image.fromarray(np.uint8(gray * 255), mode="L")
    buf = BytesIO(); image.save(buf, format="PNG")
    def val(key):
        x = getattr(ds, key, None)
        return str(x) if x not in (None, "") else "Unavailable"
    metadata = {
        "modality": val("Modality"), "studyDescription": val("StudyDescription"),
        "bodyPartExamined": val("BodyPartExamined"), "viewPosition": val("ViewPosition"),
        "imageLaterality": val("ImageLaterality"), "laterality": val("Laterality"),
        "photometric": val("PhotometricInterpretation"), "rows": int(ds.Rows), "columns": int(ds.Columns),
        "pixelSpacing": val("PixelSpacing"), "windowing": "DICOM window" if center is not None and width is not None else "Robust percentile window",
        "patientOrientation": val("PatientOrientation"), "imageOrientationPatient": val("ImageOrientationPatient"),
        "imagePositionPatient": val("ImagePositionPatient"),
        "imagerPixelSpacing": val("ImagerPixelSpacing"),
        "nominalScannedPixelSpacing": val("NominalScannedPixelSpacing"),
        "distanceSourceToDetector": val("DistanceSourceToDetector"),
        "distanceSourceToPatient": val("DistanceSourceToPatient"),
        "estimatedRadiographicMagnificationFactor": val("EstimatedRadiographicMagnificationFactor"),
        "pixelAspectRatio": val("PixelAspectRatio"),
    }
    return metadata, "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii"), image
