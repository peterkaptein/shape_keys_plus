"""
modifier_io.py — serialize a named set of modifiers (across one or more
objects) to JSON, including image references and drivers, and restore them.

Storage layout (shared with shader_io):
    <plugin_dir>/
        modifier_io.py          (this file)
        textures/               (image files)
        modifiers/<name>.json   (saved modifier data)

Drivers are serialized for:
    • modifier properties       (e.g. mod.strength)
    • texture properties        (e.g. tex.noise_scale)
    • image-user properties     (skipped — not meaningful for this use)

Driver variable types supported:
    SINGLE_PROP, TRANSFORMS, ROTATION

Blender 3.6+ recommended for full support of all driver/variable fields.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import bpy


# ──────────────────────────────────────────────────────────────────
# Paths
# ──────────────────────────────────────────────────────────────────

def plugin_dir() -> Path:
    return Path(__file__).resolve().parent


def textures_dir() -> Path:
    d = plugin_dir() / "textures"
    d.mkdir(parents=True, exist_ok=True)
    return d


def modifiers_dir() -> Path:
    d = plugin_dir() / "modifiers"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ──────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────

def _safe_filename(name: str) -> str:
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in name)


def _to_jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (list, tuple)):
        return [_to_jsonable(v) for v in value]
    if hasattr(value, "__iter__"):
        try:
            return [_to_jsonable(v) for v in value]
        except TypeError:
            pass
    return str(value)


def _format_from_ext(ext: str) -> str:
    return {
        ".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".tga": "TARGA",
        ".tif": "TIFF", ".tiff": "TIFF", ".exr": "OPEN_EXR",
        ".hdr": "HDR", ".bmp": "BMP",
    }.get(ext.lower(), "PNG")


# ──────────────────────────────────────────────────────────────────
# Image handling (shared behavior with shader_io)
# ──────────────────────────────────────────────────────────────────

def _store_image(image: bpy.types.Image) -> str | None:
    if image is None:
        return None

    ext = ".png"
    if image.filepath:
        ext = Path(image.filepath).suffix or ".png"

    dest_name = f"{_safe_filename(image.name or 'image')}{ext}"
    dest_path = textures_dir() / dest_name
    if dest_path.exists():
        return dest_name

    try:
        original_filepath = image.filepath
        original_format = image.file_format
        image.filepath_raw = str(dest_path)
        image.file_format = _format_from_ext(ext)
        image.save()
        image.filepath_raw = original_filepath
        image.file_format = original_format
        return dest_name
    except Exception:
        try:
            image.filepath_raw = original_filepath  # noqa: F821
        except Exception:
            pass
        return None


def _resolve_image(filename: str) -> bpy.types.Image | None:
    if not filename:
        return None
    path = textures_dir() / filename
    if not path.exists():
        return None
    abs_path = str(path)
    for img in bpy.data.images:
        if img.filepath == abs_path and img.source == 'FILE':
            return img
    try:
        return bpy.data.images.load(abs_path, check_existing=True)
    except Exception:
        return None


# ──────────────────────────────────────────────────────────────────
# Driver serialization
# ──────────────────────────────────────────────────────────────────

def _serialize_driver(drv: bpy.types.Driver) -> dict:
    """
    Serialize a single driver: type, expression, mute, and all variables.

    Variable pointer targets are stored as (id_type, id_name, data_path)
    so they can be resolved against `bpy.data` on load.
    """
    data: dict[str, Any] = {
        "type": drv.type,                    # 'SCRIPTED', 'AVERAGE', …
        "expression": drv.expression,
        "is_simple_expression": getattr(drv, "is_simple_expression", False),
        "mute": drv.mute,
        "use_self": drv.use_self,
        "variables": [],
    }

    for var in drv.variables:
        v: dict[str, Any] = {
            "name": var.name,
            "type": var.type,                # 'SINGLE_PROP', 'TRANSFORMS', …
        }

        if var.type == 'SINGLE_PROP':
            # Single-property variable: id + data_path
            tgt = var.targets[0] if var.targets else None
            if tgt is not None and tgt.id is not None:
                v["id_type"] = tgt.id_type
                v["id_name"] = tgt.id.name
                v["data_path"] = tgt.data_path

        elif var.type == 'TRANSFORMS':
            tgt = var.targets[0] if var.targets else None
            if tgt is not None and tgt.id is not None:
                v["id_type"] = tgt.id_type
                v["id_name"] = tgt.id.name
                v["bone_target"] = getattr(tgt, "bone_target", "")
                v["transform_type"] = tgt.transform_type
                v["transform_space"] = tgt.transform_space
                v["rotation_mode"] = getattr(tgt, "rotation_mode", "AUTO")

        elif var.type == 'ROTATION':
            tgt = var.targets[0] if var.targets else None
            if tgt is not None and tgt.id is not None:
                v["id_type"] = tgt.id_type
                v["id_name"] = tgt.id.name
                v["bone_target"] = getattr(tgt, "bone_target", "")
                v["rotation_mode"] = tgt.rotation_mode

        else:
            # Unknown variable type — skip but don't fail
            pass

        data["variables"].append(v)

    return data


def _deserialize_driver(target_id: bpy.types.ID, data_path: str, data: dict) -> bool:
    """
    Create or rebuild a driver on `target_id.data_path`.

    If a driver already exists on that path, it's cleared and rebuilt so
    the saved data is authoritative. Returns True on success.
    """
    try:
        # Remove any pre-existing driver on this path
        target_id.driver_remove(data_path)
    except (TypeError, AttributeError):
        # Some properties don't allow driver removal (or no driver existed)
        pass

    try:
        fcurve = target_id.driver_add(data_path)
    except (TypeError, RuntimeError):
        return False

    drv = fcurve.driver
    drv.type = data.get("type", "SCRIPTED")
    drv.expression = data.get("expression", "")
    drv.mute = data.get("mute", False)
    drv.use_self = data.get("use_self", False)

    # Rebuild variables
    for vdata in data.get("variables", []):
        var = drv.variables.new()
        var.name = vdata.get("name", "var")
        var.type = vdata.get("type", "SINGLE_PROP")

        if var.type == 'SINGLE_PROP':
            tgt = var.targets[0]
            tgt.id_type = vdata.get("id_type", "OBJECT")
            id_name = vdata.get("id_name")
            if id_name:
                tgt.id = bpy.data.objects.get(id_name) if tgt.id_type == "OBJECT" \
                    else _resolve_id(vdata.get("id_type"), id_name)
            tgt.data_path = vdata.get("data_path", "")

        elif var.type == 'TRANSFORMS':
            tgt = var.targets[0]
            tgt.id_type = vdata.get("id_type", "OBJECT")
            id_name = vdata.get("id_name")
            if id_name:
                tgt.id = _resolve_id(vdata.get("id_type"), id_name)
            tgt.bone_target = vdata.get("bone_target", "")
            tgt.transform_type = vdata.get("transform_type", "LOC_X")
            tgt.transform_space = vdata.get("transform_space", "WORLD_SPACE")
            if hasattr(tgt, "rotation_mode") and "rotation_mode" in vdata:
                try:
                    tgt.rotation_mode = vdata["rotation_mode"]
                except (AttributeError, TypeError):
                    pass

        elif var.type == 'ROTATION':
            tgt = var.targets[0]
            tgt.id_type = vdata.get("id_type", "OBJECT")
            id_name = vdata.get("id_name")
            if id_name:
                tgt.id = _resolve_id(vdata.get("id_type"), id_name)
            tgt.bone_target = vdata.get("bone_target", "")
            if "rotation_mode" in vdata:
                try:
                    tgt.rotation_mode = vdata["rotation_mode"]
                except (AttributeError, TypeError):
                    pass

    return True


def _resolve_id(id_type: str, name: str):
    """Resolve a Blender ID by type + name."""
    if id_type == "OBJECT":
        return bpy.data.objects.get(name)
    if id_type == "MESH":
        return bpy.data.meshes.get(name)
    if id_type == "ARMATURE":
        return bpy.data.armatures.get(name)
    if id_type == "MATERIAL":
        return bpy.data.materials.get(name)
    if id_type == "TEXTURE":
        return bpy.data.textures.get(name)
    if id_type == "IMAGE":
        return bpy.data.images.get(name)
    if id_type == "SCENE":
        return bpy.data.scenes.get(name)
    if id_type == "WORLD":
        return bpy.data.worlds.get(name)
    if id_type == "SHADER_NODETREE":
        return bpy.data.node_groups.get(name)
    if id_type == "NODETREE":
        return bpy.data.node_groups.get(name)
    if id_type == "LIGHT":
        return bpy.data.lights.get(name)
    if id_type == "CAMERA":
        return bpy.data.cameras.get(name)
    if id_type == "CURVE":
        return bpy.data.curves.get(name)
    if id_type == "KEY":
        return bpy.data.shape_keys.get(name)
    # Fallback: try every known ID collection
    for coll in (
        bpy.data.objects, bpy.data.meshes, bpy.data.armatures,
        bpy.data.materials, bpy.data.textures, bpy.data.images,
        bpy.data.scenes, bpy.data.worlds, bpy.data.node_groups,
        bpy.data.lights, bpy.data.cameras, bpy.data.curves,
    ):
        got = coll.get(name)
        if got is not None:
            return got
    return None


def _collect_drivers(target_id: bpy.types.ID) -> dict[str, dict]:
    """
    Return {data_path: serialized_driver} for every driver on `target_id`.
    Only fcurves that actually have drivers are included.
    """
    out: dict[str, dict] = {}
    anim = getattr(target_id, "animation_data", None)
    if anim is None:
        return out
    for fc in anim.drivers:
        # fc.data_path is the driven property, e.g. 'modifiers["Displace"].strength'
        out[fc.data_path] = _serialize_driver(fc.driver)
    return out


def _restore_drivers(target_id: bpy.types.ID, drivers: dict[str, dict]) -> int:
    """Rebuild every driver in `drivers` on `target_id`. Returns count."""
    count = 0
    for data_path, ddata in drivers.items():
        if _deserialize_driver(target_id, data_path, ddata):
            count += 1
    return count


# ──────────────────────────────────────────────────────────────────
# Texture handling (with drivers)
# ──────────────────────────────────────────────────────────────────

def _serialize_texture(tex: bpy.types.Texture | None) -> dict | None:
    if tex is None:
        return None

    data: dict[str, Any] = {
        "name": tex.name,
        "type": tex.type,
        "drivers": _collect_drivers(tex),   # NEW
    }

    if tex.type == 'IMAGE':
        img = getattr(tex, "image", None)
        if img is not None:
            data["image_filename"] = _store_image(img)
            data["image_name"] = img.name
        img_user = getattr(tex, "image_user", None)
        if img_user is not None:
            data["image_user"] = {
                "use_alpha": img_user.use_alpha,
                "use_auto_refresh": img_user.use_auto_refresh,
                "frame_duration": img_user.frame_duration,
                "frame_start": img_user.frame_start,
                "frame_offset": img_user.frame_offset,
            }

    elif tex.type == 'CLOUDS':
        for attr in ("noise_scale", "noise_depth", "noise_type",
                     "noise_basis", "cloud_type"):
            if hasattr(tex, attr):
                try:
                    data[attr] = _to_jsonable(getattr(tex, attr))
                except Exception:
                    pass

    elif tex.type in ('NOISE', 'MUSGRAVE', 'VORONOI', 'DISTORTED_NOISE'):
        for attr in ("noise_scale", "noise_depth", "noise_type",
                     "noise_basis", "nabla", "distance_metric"):
            if hasattr(tex, attr):
                try:
                    data[attr] = _to_jsonable(getattr(tex, attr))
                except Exception:
                    pass

    elif tex.type == 'WOOD':
        for attr in ("noise_basis", "wood_type", "noise_basis_2", "turbulence"):
            if hasattr(tex, attr):
                try:
                    data[attr] = _to_jsonable(getattr(tex, attr))
                except Exception:
                    pass

    elif tex.type == 'MARBLE':
        for attr in ("noise_basis", "noise_basis_2", "marble_type",
                     "noise_scale", "turbulence", "noise_depth"):
            if hasattr(tex, attr):
                try:
                    data[attr] = _to_jsonable(getattr(tex, attr))
                except Exception:
                    pass

    return data


def _deserialize_texture(data: dict | None) -> bpy.types.Texture | None:
    if not data:
        return None

    name = data.get("name") or "Tex"
    tex_type = data.get("type", "IMAGE")

    existing = bpy.data.textures.get(name)
    if existing is not None and existing.type == tex_type:
        tex = existing
    else:
        tex = bpy.data.textures.new(name, type=tex_type)

    if tex_type == 'IMAGE':
        filename = data.get("image_filename")
        img = _resolve_image(filename) if filename else None
        if img is not None:
            tex.image = img
        img_user_data = data.get("image_user")
        if img_user_data and hasattr(tex, "image_user"):
            for k, v in img_user_data.items():
                try:
                    setattr(tex.image_user, k, v)
                except (AttributeError, TypeError):
                    pass
    else:
        for attr in ("noise_scale", "noise_depth", "noise_type", "noise_basis",
                     "cloud_type", "nabla", "distance_metric",
                     "wood_type", "noise_basis_2", "turbulence", "marble_type"):
            if attr in data and hasattr(tex, attr):
                try:
                    setattr(tex, attr, data[attr])
                except (AttributeError, TypeError):
                    pass

    # Restore drivers on the texture (NEW)
    _restore_drivers(tex, data.get("drivers", {}))

    return tex


# ──────────────────────────────────────────────────────────────────
# Modifier serialization (with drivers)
# ──────────────────────────────────────────────────────────────────

_SKIP_PROPS = {
    "rna_type", "name", "type", "show_viewport", "show_render",
    "show_in_editmode", "show_on_cage", "show_expanded",
    "use_apply_on_spline", "is_active", "is_override_data",
}


def _serialize_modifier(mod: bpy.types.Modifier) -> dict:
    data: dict[str, Any] = {
        "name": mod.name,
        "type": mod.type,
        "show_viewport": mod.show_viewport,
        "show_render": mod.show_render,
        "show_in_editmode": mod.show_in_editmode,
        "show_on_cage": mod.show_on_cage,
        "drivers": _collect_drivers(mod),      # NEW
    }

    rna = mod.bl_rna
    for prop in rna.properties:
        pid = prop.identifier
        if pid in _SKIP_PROPS:
            continue
        if prop.type == 'POINTER':
            if pid == "texture":
                tex = getattr(mod, pid, None)
                data[pid] = _serialize_texture(tex)
            elif pid in ("object", "target", "origin"):
                obj = getattr(mod, pid, None)
                data[pid] = obj.name if obj is not None else None
            continue
        if prop.type == 'COLLECTION':
            continue
        try:
            data[pid] = _to_jsonable(getattr(mod, pid))
        except (AttributeError, TypeError):
            pass

    return data


def _deserialize_modifier(mod: bpy.types.Modifier, data: dict) -> None:
    rna = mod.bl_rna

    for pid, val in data.items():
        if pid in _SKIP_PROPS or pid == "drivers":
            continue
        if pid not in rna.properties:
            continue
        prop = rna.properties[pid]

        if prop.type == 'POINTER':
            if pid == "texture":
                tex = _deserialize_texture(val)
                if tex is not None:
                    try:
                        setattr(mod, pid, tex)
                    except (AttributeError, TypeError):
                        pass
            elif pid in ("object", "target", "origin"):
                obj = bpy.data.objects.get(val) if val else None
                try:
                    setattr(mod, pid, obj)
                except (AttributeError, TypeError):
                    pass
            continue

        if prop.type == 'COLLECTION':
            continue

        try:
            setattr(mod, pid, val)
        except (AttributeError, TypeError, ValueError):
            pass

    # Restore drivers LAST, after all plain values are in place, so
    # driver evaluation sees a stable base state.
    _restore_drivers(mod, data.get("drivers", {}))


# ──────────────────────────────────────────────────────────────────
# Object-level
# ──────────────────────────────────────────────────────────────────

def _serialize_modifiers_on_object(obj: bpy.types.Object, names: list[str]) -> list[dict]:
    out = []
    for mod_name in names:
        mod = obj.modifiers.get(mod_name)
        if mod is None:
            continue
        out.append(_serialize_modifier(mod))
    return out


def _restore_modifiers_on_object(obj: bpy.types.Object, serialized: list[dict]) -> list[str]:
    created = []
    for mdata in serialized:
        name = mdata.get("name", "Modifier")
        mod_type = mdata.get("type")
        existing = obj.modifiers.get(name)

        if existing is not None and existing.type == mod_type:
            mod = existing
        else:
            if existing is not None:
                obj.modifiers.remove(existing)
            mod = obj.modifiers.new(name=name, type=mod_type)
            created.append(name)

        _deserialize_modifier(mod, mdata)

    return created


# ──────────────────────────────────────────────────────────────────
# Bundle API
# ──────────────────────────────────────────────────────────────────

def serialize_modifiers(targets: list[tuple[bpy.types.Object, list[str]]]) -> dict:
    objects_data = []
    for obj, names in targets:
        if obj is None or not names:
            continue
        serialized = _serialize_modifiers_on_object(obj, names)
        if serialized:
            objects_data.append({
                "object_name": obj.name,
                "modifiers": serialized,
            })
    return {
        "version": 2,                      # bumped: now includes drivers
        "objects": objects_data,
    }


def deserialize_modifiers(data: dict, object_resolver=None) -> dict[str, list[str]]:
    if object_resolver is None:
        object_resolver = bpy.data.objects.get
    result: dict[str, list[str]] = {}
    for obj_data in data.get("objects", []):
        obj_name = obj_data.get("object_name")
        obj = object_resolver(obj_name)
        if obj is None:
            result[obj_name] = []
            continue
        created = _restore_modifiers_on_object(obj, obj_data.get("modifiers", []))
        result[obj_name] = created
    return result


# ──────────────────────────────────────────────────────────────────
# Disk API
# ──────────────────────────────────────────────────────────────────

def save_modifiers(targets, filename: str) -> Path:
    if not filename.endswith(".json"):
        filename += ".json"
    dest = modifiers_dir() / _safe_filename(filename)
    data = serialize_modifiers(targets)
    with dest.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return dest


def load_modifiers(filename: str, object_resolver=None) -> dict[str, list[str]]:
    if not filename.endswith(".json"):
        filename += ".json"
    src = modifiers_dir() / _safe_filename(filename)
    with src.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return deserialize_modifiers(data, object_resolver=object_resolver)


# ──────────────────────────────────────────────────────────────────
# Quick test
# ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    obj = bpy.context.object
    if not obj or not obj.modifiers:
        print("Add at least one modifier to the active object.")
    else:
        names = [m.name for m in obj.modifiers]
        path = save_modifiers([(obj, names)], "test_modifiers")
        print(f"saved {len(names)} modifiers → {path}")

        for n in list(names):
            m = obj.modifiers.get(n)
            if m:
                obj.modifiers.remove(m)

        created = load_modifiers("test_modifiers")
        print(f"restored → {created}")