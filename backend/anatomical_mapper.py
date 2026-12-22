import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "anatomy_mapping.json"
INVENTORY = ROOT / "assets" / "z-anatomy" / "mesh_inventory.json"


def _side(name: str) -> str:
    n = name.casefold()
    if ".l" in n or n.startswith("left ") or " left " in n:
        return "left"
    if ".r" in n or n.startswith("right ") or " right " in n:
        return "right"
    return "unknown"


def map_anatomy(label: str, laterality: str = "unknown"):
    mapping = json.loads(CONFIG.read_text(encoding="utf-8"))["classes"].get(label)
    if mapping is None:
        return {"group": label.replace("_", " ").title(), "mesh_names": [], "mesh_labels": {}, "laterality": "unknown",
                "status": "unmatched", "unmatched_mesh_names": [], "side_coverage": [], "side_warning": None}

    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    exported = {row["exported_mesh_name"]: row for row in inventory["meshes"] if row["export_success"]}
    requested = mapping["mesh_names"]
    matched = [name for name in requested if name in exported]
    missing = [name for name in requested if name not in exported]
    side = laterality.casefold() if laterality.casefold() in {"left", "right"} else "unknown"
    side_coverage = sorted({exported[name]["laterality"] for name in matched if exported[name]["laterality"] in {"left", "right"}})
    side_warning = None
    if len(side_coverage) == 1:
        side_warning = f"The selected Z-Anatomy collection contains only {side_coverage[0]}-side meshes for this mapped region."
    if side != "unknown":
        matched = [name for name in matched if exported[name]["laterality"] in {side, "unknown"}]
    return {"group": mapping["group"], "mesh_names": matched,
            "mesh_labels": {name: mapping["mesh_labels"][name] for name in matched},
            "laterality": side, "status": "mapped" if matched else "unmatched",
            "unmatched_mesh_names": missing, "side_coverage": side_coverage, "side_warning": side_warning}
