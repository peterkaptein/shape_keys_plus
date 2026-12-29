"""
shader_io.py — serialize a Blender shader (node tree + nested node groups)
to JSON and back, with image references copied into a /textures folder.

Storage layout:
    <plugin_dir>/
        shader_io.py           (this file)
        textures/              (image files referenced by the shader)
        shaders/<name>.json    (saved shader data)

Node groups are serialized once each (by name) and referenced from group
nodes. Nested groups are captured recursively. Group interfaces (inputs /
outputs) are rebuilt on load so external links reconnect correctly.

Blender 3.6+ required for group interface APIs (`group.interface`).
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
    """Directory containing this module (the plugin root)."""
    return Path(__file__).resolve().parent


def textures_dir() -> Path:
    d = plugin_dir() / "textures"
    d.mkdir(parents=True, exist_ok=True)
    return d


def shaders_dir() -> Path:
    d = plugin_dir() / "shaders"
    d.mkdir(parents=True, exist_ok=True)
    return d


# ──────────────────────────────────────────────────────────────────
# Small helpers
# ──────────────────────────────────────────────────────────────────

_SOCKET_VALUE_PROPS = (
    "default_value",
    "default_vector",
    "default_color",
    "default_float",
    "default_int",
    "default_bool",
)


def _to_jsonable(value: Any) -> Any:
    """Convert Blender mathutils / tuples / colors to JSON-safe types."""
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


def _serialize_socket_value(socket: bpy.types.NodeSocket) -> Any:
    for attr in _SOCKET_VALUE_PROPS:
        if hasattr(socket, attr):
            return _to_jsonable(getattr(socket, attr))
    return None


def _deserialize_socket_value(socket, value: Any) -> None:
    """Write a JSON-loaded value back into a socket/interface item."""
    if value is None:
        return
    if not hasattr(socket, "default_value"):
        return
    try:
        current = socket.default_value
        if isinstance(current, (bool, int, float, str)):
            socket.default_value = type(current)(value)
        elif hasattr(current, "__iter__"):
            n = len(current)
            socket.default_value = tuple(value)[:n]
        else:
            socket.default_value = value
    except (TypeError, ValueError, AttributeError):
        pass


def _safe_filename(name: str) -> str:
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in name)


def _format_from_ext(ext: str) -> str:
    return {
        ".png": "PNG",
        ".jpg": "JPEG",
        ".jpeg": "JPEG",
        ".tga": "TARGA",
        ".tif": "TIFF",
        ".tiff": "TIFF",
        ".exr": "OPEN_EXR",
        ".hdr": "HDR",
        ".bmp": "BMP",
    }.get(ext.lower(), "PNG")


# ──────────────────────────────────────────────────────────────────
# Image handling
# ──────────────────────────────────────────────────────────────────

def _store_image(image: bpy.types.Image) -> str | None:
    """Copy image pixels into textures/ and return the filename."""
    if image is None:
        return None

    name = image.name or "image"
    ext = ".png"
    if image.filepath:
        ext = Path(image.filepath).suffix or ".png"

    dest_name = f"{_safe_filename(name)}{ext}"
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
# Node serialization
# ──────────────────────────────────────────────────────────────────

def _serialize_node(node: bpy.types.Node) -> dict:
    data: dict[str, Any] = {
        "name": node.name,
        "type": node.bl_idname,
        "label": node.label,
        "location": [node.location.x, node.location.y],
        "width": node.width,
        "height": node.height,
        "mute": node.mute,
    }

    # Node-group reference (contents stored separately, once, at top level)
    if node.bl_idname == "ShaderNodeGroup":
        data["node_group"] = node.node_tree.name if node.node_tree else None

    elif node.bl_idname == "ShaderNodeTexImage":
        img = node.image
        if img is not None:
            data["image_filename"] = _store_image(img)
            data["image_name"] = img.name
        data["interpolation"] = getattr(node, "interpolation", "Linear")
        data["extension"] = getattr(node, "extension", "REPEAT")
        data["projection"] = getattr(node, "projection", "FLAT")

    elif node.bl_idname == "ShaderNodeTexCoord":
        data["object"] = getattr(getattr(node, "object", None), "name", None)

    elif node.bl_idname == "ShaderNodeMapping":
        data["vector_type"] = getattr(node, "vector_type", "POINT")

    elif node.bl_idname == "ShaderNodeTexNoise":
        # Procedural noise: common node-level attributes (not sockets)
        for attr in ("noise_dimensions", "noise_type", "normalize"):
            if hasattr(node, attr):
                try:
                    data[attr] = getattr(node, attr)
                except Exception:
                    pass

    elif node.bl_idname == "ShaderNodeTexVoronoi":
        for attr in ("voronoi_dimensions", "feature", "distance"):
            if hasattr(node, attr):
                try:
                    data[attr] = getattr(node, attr)
                except Exception:
                    pass

    elif node.bl_idname == "ShaderNodeTexWave":
        for attr in ("wave_type", "bands_direction", "wave_profile"):
            if hasattr(node, attr):
                try:
                    data[attr] = getattr(node, attr)
                except Exception:
                    pass

    # Unlinked input socket defaults
    inputs = {}
    for sock in node.inputs:
        if sock.is_linked:
            continue
        val = _serialize_socket_value(sock)
        if val is not None:
            inputs[sock.name] = val
    data["inputs"] = inputs

    return data


def _serialize_links(tree: bpy.types.NodeTree) -> list[dict]:
    return [
        {
            "from_node": link.from_node.name,
            "from_socket": link.from_socket.name,
            "to_node": link.to_node.name,
            "to_socket": link.to_socket.name,
        }
        for link in tree.links
    ]


def _find_output_node_name(tree: bpy.types.NodeTree) -> str | None:
    for n in tree.nodes:
        if n.bl_idname == "ShaderNodeOutputMaterial":
            return n.name
    return None


# ──────────────────────────────────────────────────────────────────
# Node-group serialization (recursive)
# ──────────────────────────────────────────────────────────────────

def _serialize_node_group(group: bpy.types.NodeTree, seen: set[str]) -> dict | None:
    """Serialize one group's tree. Recurses via collect_groups; the
    caller is responsible for recursing into nested groups, so this
    function only records the group's own nodes and interface."""
    if group.name in seen:
        return None
    seen.add(group.name)

    interface = []
    if hasattr(group, "interface"):
        for item in group.interface.items_tree:
            if item.item_type != "SOCKET":
                continue
            entry = {
                "name": item.name,
                "item_type": item.item_type,
                "in_out": getattr(item, "in_out", None),
                "socket_type": getattr(item, "socket_type", None),
                "default_value": _to_jsonable(getattr(item, "default_value", None)),
            }
            interface.append(entry)

    return {
        "name": group.name,
        "description": getattr(group, "description", ""),
        "interface": interface,
        "nodes": [_serialize_node(n) for n in group.nodes],
        "links": _serialize_links(group),
        "output_node": _find_output_node_name(group),
    }


def _collect_groups(tree: bpy.types.NodeTree) -> list[dict]:
    """Walk a tree and every nested group, serializing each group once."""
    seen: set[str] = set()
    result: list[dict] = []

    def visit(node_tree: bpy.types.NodeTree) -> None:
        for n in node_tree.nodes:
            if n.bl_idname == "ShaderNodeGroup" and n.node_tree is not None:
                g = _serialize_node_group(n.node_tree, seen)
                if g is not None:
                    result.append(g)
                    visit(n.node_tree)

    visit(tree)
    return result


# ──────────────────────────────────────────────────────────────────
# Material-level serialization
# ──────────────────────────────────────────────────────────────────

def serialize_shader(material: bpy.types.Material) -> dict:
    if material is None or material.node_tree is None:
        raise ValueError("material has no node tree")

    tree = material.node_tree
    return {
        "version": 2,
        "material_name": material.name,
        "use_nodes": material.use_nodes,
        "blend_method": getattr(material, "blend_method", "OPAQUE"),
        "shadow_method": getattr(material, "shadow_method", "OPAQUE"),
        "nodes": [_serialize_node(n) for n in tree.nodes],
        "links": _serialize_links(tree),
        "output_node": _find_output_node_name(tree),
        "node_groups": _collect_groups(tree),
    }


# ──────────────────────────────────────────────────────────────────
# Node deserialization
# ──────────────────────────────────────────────────────────────────

def _deserialize_node(tree: bpy.types.NodeTree, data: dict) -> bpy.types.Node:
    node_type = data["type"]
    try:
        node = tree.nodes.new(node_type)
    except RuntimeError:
        raise RuntimeError(f"Cannot create node of type {node_type!r}")

    node.name = data.get("name", node.name)
    node.label = data.get("label", "")
    loc = data.get("location", [0, 0])
    node.location = (loc[0], loc[1])
    if "width" in data:
        node.width = data["width"]
    if "height" in data:
        node.height = data["height"]
    if "mute" in data:
        try:
            node.mute = data["mute"]
        except Exception:
            pass

    if node_type == "ShaderNodeTexImage":
        filename = data.get("image_filename")
        img = _resolve_image(filename) if filename else None
        if img is not None:
            node.image = img
        for attr in ("interpolation", "extension", "projection"):
            if attr in data:
                try:
                    setattr(node, attr, data[attr])
                except (AttributeError, TypeError):
                    pass

    elif node_type == "ShaderNodeMapping":
        if "vector_type" in data:
            try:
                node.vector_type = data["vector_type"]
            except (AttributeError, TypeError):
                pass

    elif node_type in ("ShaderNodeTexNoise", "ShaderNodeTexVoronoi", "ShaderNodeTexWave"):
        for attr in ("noise_dimensions", "noise_type", "normalize",
                     "voronoi_dimensions", "feature", "distance",
                     "wave_type", "bands_direction", "wave_profile"):
            if attr in data and hasattr(node, attr):
                try:
                    setattr(node, attr, data[attr])
                except (AttributeError, TypeError):
                    pass

    # Restore unlinked input defaults
    for sock_name, value in data.get("inputs", {}).items():
        sock = node.inputs.get(sock_name)
        if sock is not None and not sock.is_linked:
            _deserialize_socket_value(sock, value)

    return node


def _wire_links(tree: bpy.types.NodeTree, created: dict, links: list[dict]) -> None:
    for link_data in links:
        fn = created.get(link_data["from_node"])
        tn = created.get(link_data["to_node"])
        if not fn or not tn:
            continue
        fs = fn.outputs.get(link_data["from_socket"])
        ts = tn.inputs.get(link_data["to_socket"])
        if fs is None or ts is None:
            continue
        try:
            tree.links.new(fs, ts)
        except RuntimeError:
            pass


# ──────────────────────────────────────────────────────────────────
# Node-group deserialization
# ──────────────────────────────────────────────────────────────────

def _rebuild_node_group(gdata: dict) -> bpy.types.NodeTree:
    """Rebuild (or reuse) a node group from its serialized dict."""
    gname = gdata["name"]
    group = bpy.data.node_groups.get(gname)

    if group is None:
        group = bpy.data.node_groups.new(gname, "ShaderNodeTree")
    else:
        group.nodes.clear()
        if hasattr(group, "interface"):
            for item in list(group.interface.items_tree):
                if item.item_type == "SOCKET":
                    try:
                        group.interface.remove(item)
                    except Exception:
                        pass

    # Rebuild interface sockets (inputs / outputs)
    if hasattr(group, "interface"):
        for entry in gdata.get("interface", []):
            if entry["item_type"] != "SOCKET":
                continue
            try:
                new_sock = group.interface.new_socket(
                    name=entry["name"],
                    in_out=entry["in_out"],
                    socket_type=entry["socket_type"],
                )
                if entry.get("default_value") is not None:
                    _deserialize_socket_value(new_sock, entry["default_value"])
            except Exception:
                pass

    # Rebuild nodes
    created: dict[str, bpy.types.Node] = {}
    for node_data in gdata.get("nodes", []):
        node = _deserialize_node(group, node_data)
        created[node.name] = node

    # Wire internal links
    _wire_links(group, created, gdata.get("links", []))

    return group


# ──────────────────────────────────────────────────────────────────
# Material deserialization
# ──────────────────────────────────────────────────────────────────

def deserialize_shader(data: dict, material: bpy.types.Material | None = None) -> bpy.types.Material:
    if material is None:
        name = data.get("material_name", "Shader")
        material = bpy.data.materials.get(name)
        if material is None:
            material = bpy.data.materials.new(name)
    material.use_nodes = True

    tree = material.node_tree
    tree.nodes.clear()

    # 1. Rebuild all node groups FIRST so group nodes can point at them.
    rebuilt_groups: dict[str, bpy.types.NodeTree] = {}
    for gdata in data.get("node_groups", []):
        rebuilt_groups[gdata["name"]] = _rebuild_node_group(gdata)

    # 2. Rebuild the top-level nodes.
    created: dict[str, bpy.types.Node] = {}
    for node_data in data.get("nodes", []):
        node = _deserialize_node(tree, node_data)
        if node_data.get("type") == "ShaderNodeGroup":
            gname = node_data.get("node_group")
            if gname and gname in rebuilt_groups:
                node.node_tree = rebuilt_groups[gname]
        created[node.name] = node

    # 3. Wire top-level links.
    _wire_links(tree, created, data.get("links", []))

    # 4. Material-level settings.
    for attr in ("blend_method", "shadow_method"):
        if attr in data:
            try:
                setattr(material, attr, data[attr])
            except (AttributeError, TypeError):
                pass

    return material


# ──────────────────────────────────────────────────────────────────
# Public disk API
# ──────────────────────────────────────────────────────────────────

def save_shader(material: bpy.types.Material, filename: str) -> Path:
    if not filename.endswith(".json"):
        filename += ".json"
    dest = shaders_dir() / _safe_filename(filename)
    data = serialize_shader(material)
    with dest.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return dest


def load_shader(filename: str, material: bpy.types.Material | None = None) -> bpy.types.Material:
    if not filename.endswith(".json"):
        filename += ".json"
    src = shaders_dir() / _safe_filename(filename)
    with src.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return deserialize_shader(data, material=material)


# ──────────────────────────────────────────────────────────────────
# Quick test from Blender's Text Editor
# ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    mat = bpy.context.object.active_material
    if mat is None:
        print("No active material on the active object.")
    else:
        path = save_shader(mat, "test_shader")
        print(f"saved → {path}")
        new_mat = load_shader("test_shader")
        print(f"loaded → {new_mat.name} ({len(new_mat.node_tree.nodes)} nodes)")
        print(f"node groups → {[g.name for g in bpy.data.node_groups]}")
        