"""Export only the source Z-Anatomy skeletal-system collection and inventory it."""
import bpy
import json
import re
import struct
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "assets" / "Z-Anatomy.blend"
OUTDIR = ROOT / "assets" / "z-anatomy"
GLB = OUTDIR / "skeleton.glb"
INVENTORY = OUTDIR / "mesh_inventory.json"
COLLECTION_NAME = "1:Skeletal system"

bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
collection = bpy.data.collections.get(COLLECTION_NAME)
if collection is None:
    raise RuntimeError(f"Required Blender collection not found: {COLLECTION_NAME}")

meshes = [o for o in collection.all_objects if o.type == "MESH"]
if not meshes:
    raise RuntimeError(f"No mesh objects found in {COLLECTION_NAME}")

OUTDIR.mkdir(parents=True, exist_ok=True)
for obj in bpy.context.view_layer.objects:
    obj.select_set(False)
for obj in meshes:
    obj.hide_set(False)
    obj.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]

def find_layer_collection(layer, target):
    if layer.collection == target:
        return layer
    for child in layer.children:
        found = find_layer_collection(child, target)
        if found:
            return found
    return None

active_collection = find_layer_collection(bpy.context.view_layer.layer_collection, collection)
if active_collection is None:
    raise RuntimeError("Could not activate the skeletal collection in the current view layer")
bpy.context.view_layer.active_layer_collection = active_collection

bpy.ops.export_scene.gltf(
    filepath=str(GLB),
    export_format="GLB",
    use_selection=False,
    use_visible=False,
    use_active_collection=True,
    use_active_collection_with_nested=True,
    collection=COLLECTION_NAME,
    export_apply=False,
    export_materials="EXPORT",
    export_extras=True,
)

raw = GLB.read_bytes()
magic, version, total = struct.unpack_from("<4sII", raw, 0)
if magic != b"glTF" or version != 2 or total != len(raw):
    raise RuntimeError("Blender output is not a valid GLB v2 file")
json_len, chunk_type = struct.unpack_from("<I4s", raw, 12)
if chunk_type != b"JSON":
    raise RuntimeError("GLB is missing its JSON scene chunk")
gltf = json.loads(raw[20:20 + json_len].decode("utf-8"))
exported_nodes = {node.get("name", "") for node in gltf.get("nodes", []) if "mesh" in node}

def three_name(name):
    # Matches THREE.PropertyBinding.sanitizeNodeName used by GLTFLoader.
    return re.sub(r"[\[\]\.\:/]", "", re.sub(r"\s", "_", name))

excluded_group_names = {
    COLLECTION_NAME.lower(), "left side", "right side", "osteology'", "osteology", "teeth'", "cranium'",
}
def group_for(obj):
    candidates = [c.name for c in obj.users_collection if c.name.lower() not in excluded_group_names]
    broad = {"head", "neck", "thorax", "vertebral column", "upper limb", "lower limb", "trunk", "pelvis"}
    specific = [x for x in candidates if x.lower() not in broad]
    return (specific or candidates or ["Skeletal system"])[-1]

def side_for(name):
    n = name.lower()
    if re.search(r"(?:\.l(?:\.|$)|\bleft\b)", n): return "left"
    if re.search(r"(?:\.r(?:\.|$)|\bright\b)", n): return "right"
    return "unknown"

records = []
for obj in meshes:
    corners = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
    lo = [min(v[i] for v in corners) for i in range(3)]
    hi = [max(v[i] for v in corners) for i in range(3)]
    records.append({
        "blender_object_name": obj.name,
        "gltf_node_name": obj.name if obj.name in exported_nodes else None,
        "exported_mesh_name": three_name(obj.name) if obj.name in exported_nodes else None,
        "anatomical_group": group_for(obj),
        "laterality": side_for(obj.name),
        "bounding_box_world": {"min": lo, "max": hi},
        "vertex_count": len(obj.data.vertices),
        "polygon_count": len(obj.data.polygons),
        "export_success": obj.name in exported_nodes,
        "export_note": "" if obj.name in exported_nodes else ("Source object has no polygon geometry." if not obj.data.polygons else "Mesh object was not present in the exported GLB."),
    })

missing = [r["blender_object_name"] for r in records if not r["export_success"]]
inventory = {
    "source_blend": "../Z-Anatomy.blend",
    "source_collection": COLLECTION_NAME,
    "export_file": "skeleton.glb",
    "coordinate_note": "Bounding boxes are Blender world-space coordinates before glTF axis conversion.",
    "source_mesh_count": len(meshes),
    "exported_mesh_count": len(exported_nodes),
    "missing_from_export": missing,
    "meshes": records,
}
INVENTORY.write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"SOURCE_COLLECTION={COLLECTION_NAME}")
print(f"SOURCE_MESHES={len(meshes)} EXPORTED_MESHES={len(exported_nodes)} MISSING={len(missing)}")
print(f"GLB={GLB} SIZE={GLB.stat().st_size}")
if missing:
    print("MISSING_NAMES=" + json.dumps(missing, ensure_ascii=False))
