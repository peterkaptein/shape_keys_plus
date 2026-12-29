
import json
import os

import bpy  # type: ignore

from ..utils.blender_objects_find_functions import resolve_object_id_to_object
from ...DAZ_helpers.utils.shapekey_functions import ensure_shapekeys


def import_json_shapekey_data(mesh_obj, json_path):
    """
    Read a JSON file containing shape key deltas and create the shape key in Blender.

    Expected JSON formats:
      1. Output of export_shapekey_to_dsf (full DSON):
         {"modifier_library": [{"name": ..., "morph": {"deltas": {"values": [[idx, x, y, z], ...]}}}]}
      2. Simple format:
         {"name": "...", "vertex_count": N, "deltas": [[idx, x, y, z], ...]}

    :param mesh_obj: The mesh object to add the shape key to
    :param json_path: Path to the JSON file
    :param shapekey_name: Optional override for the shape key name
    :return: The created ShapeKey (bpy.types.ShapeKey)
    """
    if not os.path.isfile(json_path):
        raise FileNotFoundError(f"JSON not found: {json_path}")

    if mesh_obj.type != "MESH":
        raise ValueError(f"{mesh_obj.name} is not a mesh")

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # --- Parse the JSON into (name, vertex_count, deltas) ---
    name, vertex_count, deltas, driver_data = normalize_shapekey_json(data)

    create_shapekey_from_json_data(mesh_obj, name, vertex_count, deltas)
    parse_shapekey_driver(mesh_obj, driver_data)

    # TODO: Create folder structure, put shapekey in there



def parse_shapekey_driver(mesh_obj, driver_data):
    """
    Restore a shapekey driver from a JSON file written by export_shapekey_driver.

    :param mesh_obj: The mesh object whose shapekey should receive the driver
    :param filepath: Path to the JSON file
    :return: The driver fcurve, or None if nothing was imported
    """

    if not driver_data.get("has_driver"):
        print("No driver")
        return None

    sk_name = driver_data["shapekey_name"]
    ensure_shapekeys(mesh_obj)
    
    if sk_name not in mesh_obj.data.shape_keys.key_blocks:
        print(f"Shape key '{sk_name}' not found on {mesh_obj.name}")
        return

    shapekey = mesh_obj.data.shape_keys.key_blocks[sk_name]
    key_data = shapekey.id_data  # the Key datablock

    # Remove any existing driver on this shapekey
    if key_data.animation_data:
        existing = key_data.animation_data.drivers.find(driver_data["data_path"])
        if existing:
            key_data.animation_data.drivers.remove(existing)

    # Create the driver
    fcurve = shapekey.driver_add("value")
    driver = fcurve.driver
    driver.type = driver_data["driver_type"]
    driver.expression = driver_data["expression"]
    driver.use_self = driver_data.get("use_self", False)

    # Clear default variables (driver_add creates one by default)
    driver.variables.clear()

    # Rebuild variables
    for var_info in driver_data["variables"]:
        var = driver.variables.new()
        var.name = var_info["name"]
        var.type = var_info["type"]
        # driver.variables.new() creates one target by default; adjust count
        while len(var.targets) < len(var_info["targets"]):
            var.targets.new()
        while len(var.targets) > len(var_info["targets"]):
            var.targets.remove(var.targets[-1])

        for tgt, tgt_info in zip(var.targets, var_info["targets"]):
            if tgt_info["id"] is not None:
                target_id = bpy.data.objects.get(tgt_info["id"])
                if target_id is None:
                    # Try other ID collections by type
                    target_id = resolve_object_id_to_object(tgt_info["id_type"], tgt_info["id"])
                tgt.id = target_id
            tgt.id_type = tgt_info["id_type"]
            tgt.data_path = tgt_info["data_path"]
            tgt.bone_target = tgt_info["bone_target"]
            tgt.transform_type = tgt_info["transform_type"]
            tgt.transform_space = tgt_info["transform_space"]
            tgt.rotation_mode = tgt_info["rotation_mode"]
            tgt.use_local_space = tgt_info["use_local_space"]

    # Rebuild modifiers
    for mod_info in driver_data.get("modifiers", []):
        mod = fcurve.modifiers.new(type=mod_info["type"])
        if mod.type == 'GENERATOR':
            mod.coefficients = mod_info["coefficients"]
            mod.poly_order = mod_info["poly_order"]
            mod.use_additive = mod_info["use_additive"]
        elif mod.type == 'FNGENERATOR':
            mod.function_type = mod_info["function_type"]
            mod.amplitude = mod_info["amplitude"]
            mod.phase_multiplier = mod_info["phase_multiplier"]
            mod.phase_offset = mod_info["phase_offset"]
            mod.value_offset = mod_info["value_offset"]
            mod.use_additive = mod_info["use_additive"]

    print(f"Driver imported onto '{sk_name}' of {mesh_obj.name}")
    return fcurve


def create_shapekey_from_json_data(mesh_obj, name, vertex_count, deltas):
    # --- Ensure the mesh has a Basis shape key ---
    ensure_shapekeys(mesh_obj)

    if name in mesh_obj.data.shape_keys.key_blocks:
        print(f"Shape key '{name}' already exists on {mesh_obj.name}")
        return

    # --- Create the shape key ---
    shapekey = mesh_obj.shape_key_add(name=name, from_mix=False)

    # --- Apply deltas to the basis vertex positions ---
    basis = mesh_obj.data.shape_keys.key_blocks[0]
    verts = mesh_obj.data.vertices

    if vertex_count is not None and vertex_count != len(verts):
        raise ValueError(
            f"Vertex count mismatch: JSON says {vertex_count}, mesh has {len(verts)}"
        )

    for entry in deltas:
        idx, dx, dy, dz = entry
        if not (0 <= idx < len(verts)):
            print(f"Vertex index {idx} out of range (mesh has {len(verts)} verts)")
        base_co = basis.data[idx].co
        shapekey.data[idx].co = (
            base_co.x + dx,
            base_co.y + dy,
            base_co.z + dz,
        )

    # Optionally lock the value to 0 so it doesn't immediately deform
    shapekey.value = 0.0

    print(f"Created shape key '{name}' on {mesh_obj.name} ({len(deltas)} verts moved)")
    return shapekey

def normalize_shapekey_json(data):
    """
    Normalize the supported JSON formats into (name, vertex_count, deltas).
    Returns (name, vertex_count_or_None, [[idx, dx, dy, dz], ...]).
    """
    # Format 1: full DSON-style with modifier_library
    if "modifier_library" in data:
        mod = data["modifier_library"][0]
        name = mod.get("name", "ImportedMorph")
        morph = mod.get("morph", {})
        vertex_count = morph.get("vertex_count")
        deltas_block = morph.get("deltas", {})
        values = deltas_block.get("values", [])
        blender_drivers = data.get("blender_drivers", None)
        # values is a list of [idx, x, y, z]
        return name, vertex_count, values, blender_drivers

    # Format 2: simple {"name": ..., "vertex_count": ..., "deltas": [...]}
    if "deltas" in data:
        name = data.get("name", "ImportedMorph")
        vertex_count = data.get("vertex_count")
        return name, vertex_count, data["deltas"], None

    raise ValueError(
        "Unrecognized JSON format: expected 'modifier_library' or 'deltas' key"
    )
