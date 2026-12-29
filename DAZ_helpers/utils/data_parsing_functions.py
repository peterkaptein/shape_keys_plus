import json
import os

import bpy


def parse_dictionary_to_class(cls, data):
    """Build a cls instance from a dict, recursing into nested class-valued attributes."""
    obj=cls()
    for key, value in data.items():
        if not hasattr(obj, key):
            continue
        current = getattr(obj, key)

        if isinstance(value, dict) and current is not None and hasattr(current, "__dict__"):
            # Recurse using the type of the existing default value
            setattr(obj, key, parse_dictionary_to_class(type(current), value))
        elif isinstance(value, dict):
            setattr(obj, key, value)           # plain dict
        elif isinstance(value, list):
            # Recurse per-item if items are class instances
            setattr(obj, key, [
                parse_dictionary_to_class(type(current[0]), v)
                if current and hasattr(current[0], "__dict__") and isinstance(v, dict)
                else v
                for v in value
            ])
        else:
            setattr(obj, key, value)
    return obj

def load_and_inject_jsondata_into_class(filepath, target_instance):
    """
    Read a JSON file and inject its key/value pairs into a target object.

    Works with:
      - Plain Python objects (dataclasses, regular classes)
      - Blender PropertyGroup instances

    :param filepath: Path to the JSON file
    :param target_instance: The object (class instance) to populate
    :return: The target_instance (for chaining)
    :raises FileNotFoundError: if the JSON file doesn't exist
    :raises ValueError: if the JSON root is not an object (dict)
    """
    if not os.path.isfile(filepath):
        raise FileNotFoundError(f"JSON file not found: {filepath}")

    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError(f"JSON root must be an object, got {type(data).__name__}")  # noqa: TRY004

    for key, value in data.items():
        inject_json_key_value(target_instance, key, value)

    return target_instance

def inject_json_into_object(target_instance, json_string):
    data = json.loads(json_string)
    for key, value in data.items():
        inject_json_key_value(target_instance, key, value)

def inject_json_key_value(obj, key, value):
    """Assign a single key/value pair, handling nested dicts and Blender types."""
    # Skip keys that don't exist on the target (safer than crashing)
    if not hasattr(obj, key):
        print(f"Warning: '{key}' not found on {type(obj).__name__}, skipping.")
        return

    current = getattr(obj, key)

    # Nested dict -> recurse into a PropertyGroup or sub-object
    if isinstance(value, dict) and current is not None and hasattr(current, "__dict__"):
        # Blender PropertyGroup: recurse in place
        if hasattr(current, "bl_rna"):
            for k, v in value.items():
                inject_json_key_value(current, k, v)
            return
        # Plain Python nested object: recurse in place too
        if not isinstance(current, (int, float, str, bool, list, tuple)):
            for k, v in value.items():
                inject_json_key_value(current, k, v)
            return

    # Blender ID types: resolve by name
    if hasattr(obj, "bl_rna"):
        prop = obj.bl_rna.properties.get(key)
        if prop is not None:
            if prop.type == 'POINTER' and isinstance(value, str):
                # PointerProperty stored as a name string
                resolved = _resolve_pointer(prop, value)
                if resolved is not None:
                    setattr(obj, key, resolved)
                    return
            if prop.type == 'COLLECTION' and isinstance(value, list):
                # CollectionProperty: clear then re-add
                coll = getattr(obj, key)
                coll.clear()
                for item_data in value:
                    item = coll.add()
                    for k, v in item_data.items():
                        inject_json_key_value(item, k, v)
                return

    # Default: direct assignment
    try:
        setattr(obj, key, value)
    except (TypeError, ValueError) as e:
        print(f"Warning: could not set '{key}' = {value!r}: {e}")


def _resolve_pointer(prop, name):
    """Resolve a PointerProperty name to an actual Blender ID."""
    collections = {
        'OBJECT': bpy.data.objects,
        'MESH': bpy.data.meshes,
        'ARMATURE': bpy.data.armatures,
        'MATERIAL': bpy.data.materials,
        'SCENE': bpy.data.scenes,
        'COLLECTION': bpy.data.collections,
    }
    # prop.fixed_type gives the target type
    fixed = getattr(prop, "fixed_type", None)
    if fixed is not None and hasattr(fixed, "bl_rna"):
        type_name = fixed.bl_rna.identifier
        coll = collections.get(type_name)
        if coll is not None:
            return coll.get(name)
    return None




def dump_daz_object_data(obj):
    if not obj:
        print("Error: No object selected.")
        return

    print(f"\n=================== DUMPING DAZ DATA FOR: {obj.name} ===================")

    # 1. Print properties stored in the modern consolidated Daz property block
    if hasattr(obj, "daz"):
        print("\n[+] Modern 'daz' Property Group Attributes:")
        # Loop through all properties registered to this specific PointerProperty group
        for prop in obj.daz.bl_rna.properties:
            if prop.identifier != "rna_type":
                val = getattr(obj.daz, prop.identifier)
                print(f"    - daz.{prop.identifier} = {val}")

    # 2. Print historical/legacy Diffeomorphic nested dictionary blocks
    if "daz_importer" in obj:
        print("\n[+] Found 'daz_importer' Legacy Dictionary Block:")
        daz_dict = obj["daz_importer"]
        if hasattr(daz_dict, "items"):
            for key, val in daz_dict.items():
                print(f"    - {key}: {val}")
        else:
            print(f"    - Value (raw): {daz_dict}")

    # 3. Print any raw top-level custom properties stamped by the importer
    print("\n[+] Top-level Custom Properties:")
    custom_props = [k for k in obj.keys() if k not in ['_RNA_UI', 'daz_importer', 'daz']]
    if custom_props:
        for prop in custom_props:
            print(f"    - [{prop}]: {obj[prop]}")
    else:
        print("    (None found at top level)")

    print("========================================================================\n")

