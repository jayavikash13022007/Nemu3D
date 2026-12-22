"""Create exact classifier-to-mesh mappings from the exported GLB inventory."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "assets" / "z-anatomy" / "mesh_inventory.json"
OUTPUT = ROOT / "config" / "anatomy_mapping.json"

EXCLUDED = ("ligament", "cartilage", "joint", "disc", "capsule", "membrane", "tendon", "muscle", "region", "cord")
HAND_CARPALS = ("capitate", "hamate", "lunate", "pisiform", "scaphoid", "trapezium", "trapezoid", "triquetrum")
FOOT_TARSALS = ("talus", "calcaneus", "cuneiform", "navicular", "cuboid")
HEAD_TERMS = (
    "parietal", "frontal bone", "occipital bone", "sphenoid", "temporal bone", "ethmoid", "nasal bone",
    "lacrimal", "lacrimal", "concha bone", "maxilla", "palatine bone", "zygomatic", "vomer", "mandible",
    "hyoid bone",
)
MAPPING_GROUPS = {
    "ABDOMEN": ("Abdominal skeleton", lambda n: n.startswith(("l1", "l2", "l3", "l4", "l5")) or any(x in n for x in ("11th rib", "12th rib"))),
    "ANKLE": ("Ankle", lambda n: any(x in n for x in ("tibia", "fibula", "talus", "calcaneus", "navicular")) or "malleolus" in n),
    "ARM": ("Upper arm", lambda n: n.startswith("humerus")),
    "CERVICAL_SPINE": ("Cervical spine", lambda n: n in {f"c{i}" for i in range(1, 8)}),
    "CHEST": ("Thoracic cage", lambda n: "rib" in n or "sternum" in n or n == "manubrium" or n in {f"t{i}" for i in range(1, 13)} or n.startswith(("scapula", "clavicle"))),
    "DORSAL_SPINE": ("Thoracic spine", lambda n: n in {f"t{i}" for i in range(1, 13)}),
    "ELBOW": ("Elbow region", lambda n: n.startswith(("humerus", "radius", "ulna"))),
    "EXTREMITY": ("Appendicular skeleton", lambda n: any(x in n for x in ("humerus", "radius", "ulna", "scapula", "clavicle", "femur", "tibia", "fibula", "patella", "hip bone", "metacarpal", "metatarsal", "phalanx", "capitate", "hamate", "lunate", "pisiform", "scaphoid", "trapezium", "trapezoid", "triquetrum", "talus", "calcaneus", "cuneiform", "navicular", "cuboid"))),
    "FEMUR": ("Femur", lambda n: n.startswith("femur")),
    "FINGER": ("Finger phalanges", lambda n: "phalanx" in n and "of foot" not in n),
    "FOOT": ("Foot", lambda n: "metatarsal" in n or "of foot" in n and "phalanx" in n or "sesamoid bones of foot" in n or any(x in n for x in FOOT_TARSALS)),
    "FOREARM": ("Forearm", lambda n: n.startswith(("radius", "ulna"))),
    "HAND": ("Hand", lambda n: "metacarpal" in n or "phalanx" in n and "of foot" not in n or any(x in n for x in HAND_CARPALS)),
    "HEAD": ("Head and facial bones", lambda n: any(x in n for x in HEAD_TERMS)),
    "HEEL": ("Heel", lambda n: "calcaneus" in n),
    "HIP": ("Hip", lambda n: "hip bone" in n or n.startswith("femur")),
    "KNEE": ("Knee region", lambda n: n.startswith(("femur", "patella", "tibia"))),
    "KUB": ("Kidney, ureter and bladder region", lambda n: n.startswith(("l1", "l2", "l3", "l4", "l5", "hip bone", "sacrum"))),
    "LEG": ("Leg bones", lambda n: n.startswith(("femur", "patella", "tibia", "fibula"))),
    "LOWER_EXTREMITY": ("Lower extremity", lambda n: any(x in n for x in ("hip bone", "femur", "patella", "tibia", "fibula", "metatarsal", "of foot", "sesamoid bones of foot", "calcaneus", "talus", "navicular", "cuneiform", "cuboid"))),
    "LUMBAR_SPINE": ("Lumbar spine", lambda n: n in {f"l{i}" for i in range(1, 6)} or n == "sacrum"),
    "NASOPHARYNX": ("Nasopharyngeal bones", lambda n: any(x in n for x in ("sphenoid", "ethmoid", "vomer", "maxilla", "palatine bone", "nasal bone", "hyoid bone"))),
    "NECK": ("Neck", lambda n: n in {f"c{i}" for i in range(1, 8)} or "hyoid bone" in n),
    "PELVIS": ("Pelvis", lambda n: "hip bone" in n or n in {"sacrum", "coccyx"}),
    "PNS": ("Paranasal sinus region", lambda n: any(x in n for x in ("frontal bone", "ethmoid", "maxilla", "sphenoid"))),
    "SHOULDER": ("Shoulder girdle", lambda n: n.startswith(("scapula", "clavicle", "humerus"))),
    "SI_JOINT": ("Sacroiliac region", lambda n: "hip bone" in n or n == "sacrum"),
    "SKULL": ("Skull", lambda n: any(x in n for x in HEAD_TERMS if x != "hyoid bone")),
    "SPINE": ("Vertebral column", lambda n: n in {f"c{i}" for i in range(1, 8)} | {f"t{i}" for i in range(1, 13)} | {f"l{i}" for i in range(1, 6)} | {"sacrum", "coccyx"}),
    "TEMPORAL_BONE": ("Temporal bone", lambda n: "temporal bone" in n),
    "TIBIA": ("Tibia", lambda n: n.startswith("tibia")),
    "UPPER_EXTREMITY": ("Upper extremity", lambda n: any(x in n for x in ("scapula", "clavicle", "humerus", "radius", "ulna", "metacarpal", "phalanx", "capitate", "hamate", "lunate", "pisiform", "scaphoid", "trapezium", "trapezoid", "triquetrum")) and "of foot" not in n),
    "WRIST": ("Wrist", lambda n: n.startswith(("radius", "ulna")) or any(x in n for x in HAND_CARPALS)),
}

inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
valid = [m for m in inventory["meshes"] if m["export_success"] and not any(x in m["blender_object_name"].lower() for x in EXCLUDED)]
classes = {}
for label, (group, matches) in MAPPING_GROUPS.items():
    rows = sorted((m for m in valid if matches(m["blender_object_name"].lower())), key=lambda m: m["exported_mesh_name"])
    mesh_names = [m["exported_mesh_name"] for m in rows]
    mesh_labels = {m["exported_mesh_name"]: m["blender_object_name"] for m in rows}
    classes[label] = {"group": group, "mesh_names": mesh_names, "mesh_labels": mesh_labels}

OUTPUT.write_text(json.dumps({
    "source_collection": inventory["source_collection"],
    "inventory": "../assets/z-anatomy/mesh_inventory.json",
    "classes": classes,
}, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Wrote {OUTPUT} with {len(classes)} classifier classes")
for label, info in classes.items():
    print(f"{label}: {len(info['mesh_names'])} exact meshes")
