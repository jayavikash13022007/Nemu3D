def estimate_laterality(metadata: dict) -> dict:
    """Use only explicit DICOM side tags; the body-part classifier has no side output."""
    for key in ("imageLaterality", "laterality"):
        value = str(metadata.get(key, "")).strip().upper()
        if value in {"L", "LEFT"}:
            return {"value": "left", "source": f"DICOM {key}"}
        if value in {"R", "RIGHT"}:
            return {"value": "right", "source": f"DICOM {key}"}
    return {"value": "unknown", "source": "not available; classifier does not predict laterality"}
