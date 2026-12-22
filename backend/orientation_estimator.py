def estimate_orientation(metadata: dict) -> dict:
    """Report DICOM view metadata as a rough reference-camera hint only."""
    raw = str(metadata.get("viewPosition", "Unavailable")).strip().upper()
    if raw in {"AP", "PA", "AP SUPINE", "PA ERECT"}:
        return {"projection": raw, "source": "DICOM ViewPosition", "camera_hint": "front", "certainty": "projection metadata"}
    if raw in {"LAT", "LATERAL", "LL", "RL"}:
        return {"projection": raw, "source": "DICOM ViewPosition", "camera_hint": "side", "certainty": "projection metadata"}
    if "OBLIQUE" in raw or raw in {"LAO", "RAO", "LPO", "RPO"}:
        return {"projection": raw, "source": "DICOM ViewPosition", "camera_hint": "oblique", "certainty": "projection metadata"}
    return {"projection": "Unknown", "source": "unavailable", "camera_hint": "default", "certainty": "unknown"}
