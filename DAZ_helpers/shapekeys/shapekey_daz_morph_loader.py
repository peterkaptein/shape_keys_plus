import bpy
import json
import os
import base64
import struct
import zlib
import numpy as np


# write a function that reads the morph data from the same file 
# and applies it on a shape key. Write it for high performance, 
# fast processing. Tell me what you did to achieve this


# Here's the optimized version. The key idea: do the file parsing, 
# coordinate reads, and coordinate writes in bulk at the C level 
# (NumPy + foreach_get/foreach_set), and avoid per-vertex Python objects entirely.

# ===========================================================================
# 1. Fast decoders — all return (indices: np.int32[], deltas: (n,3) float32)
# ===========================================================================

def _decode_deltas_fast(mod):
    """
    Decode a DSF modifier's vertex deltas into NumPy arrays.

    Returns
    -------
    (indices, deltas) or (None, None)
        indices : int32 ndarray of shape (n,)
        deltas  : float32 ndarray of shape (n, 3)   — in DAZ units (cm)
    """
    deltas_raw = mod.get("deltas")
    if deltas_raw is None:
        return None, None

    vc = int(mod.get("vertex_count", 0))
    idx_raw = mod.get("vertex_indices")

    # ---- Case A: list of {"x","y","z"} dicts --------------------------
    if isinstance(deltas_raw, list):
        if not deltas_raw:
            return None, None
        if isinstance(deltas_raw[0], dict):
            # Building three lists then one fromiter is much faster than a
            # Python-level per-item Vector/array construction.
            n = len(deltas_raw)
            xs = np.fromiter((d.get("x", 0.0) for d in deltas_raw),
                             dtype=np.float32, count=n)
            ys = np.fromiter((d.get("y", 0.0) for d in deltas_raw),
                             dtype=np.float32, count=n)
            zs = np.fromiter((d.get("z", 0.0) for d in deltas_raw),
                             dtype=np.float32, count=n)
            deltas = np.stack((xs, ys, zs), axis=1)  # (n,3)
            if idx_raw is not None:
                indices = np.asarray(idx_raw, dtype=np.int32)
            else:
                indices = np.arange(n, dtype=np.int32)
            return indices, deltas

        # Flat [x,y,z,x,y,z,...] list (some exporters)
        arr = np.asarray(deltas_raw, dtype=np.float32)
        if arr.size % 3 != 0:
            raise ValueError("Flat delta array length not divisible by 3")
        n = arr.size // 3
        deltas = arr.reshape(n, 3)
        if idx_raw is not None:
            indices = np.asarray(idx_raw, dtype=np.int32)
        else:
            indices = np.arange(n, dtype=np.int32)
        return indices, deltas

    # ---- Case B: {"x":[...], "y":[...], "z":[...]} --------------------
    if isinstance(deltas_raw, dict) and "x" in deltas_raw:
        xs = np.asarray(deltas_raw["x"], dtype=np.float32)
        ys = np.asarray(deltas_raw["y"], dtype=np.float32)
        zs = np.asarray(deltas_raw["z"], dtype=np.float32)
        n = xs.size
        deltas = np.empty((n, 3), dtype=np.float32)
        deltas[:, 0] = xs
        deltas[:, 1] = ys
        deltas[:, 2] = zs
        if idx_raw is not None:
            indices = np.asarray(idx_raw, dtype=np.int32)
        else:
            indices = np.arange(n, dtype=np.int32)
        return indices, deltas

    # ---- Case C: base64-encoded compressed int16 triples ---------------
    if isinstance(deltas_raw, str):
        try:
            raw = base64.b64decode(deltas_raw)
            try:
                raw = zlib.decompress(raw)
            except zlib.error:
                pass
            # int16 little-endian triples, scaled by 1 / delta_unit
            unit = float(mod.get("delta_unit", 1.0)) or 1.0
            n = len(raw) // 6
            arr = np.frombuffer(raw, dtype='<i2', count=n * 3).reshape(n, 3)
            deltas = arr.astype(np.float32) / np.float32(unit)
            if idx_raw is not None:
                indices = np.asarray(idx_raw, dtype=np.int32)
            else:
                indices = np.arange(n, dtype=np.int32)
            return indices, deltas
        except Exception as e:
            print(f"[DSF] compressed delta decode failed: {e}")
            return None, None

    print(f"[DSF] Unrecognised deltas format: {type(deltas_raw)}")
    return None, None


# ===========================================================================
# 2. Main function
# ===========================================================================

def apply_dsf_morph_to_shape_key(
    dsf_path,
    mesh_obj,
    shape_key_name=None,
    value=1.0,
    unit_scale=0.01,
    swap_yz=False,
    mirror_x=False,
    reset_to_basis=True,
):
    """
    Read vertex-morph data from a DAZ DSF file and apply it as a shape key.

    High-performance path uses NumPy + foreach_get/foreach_set for
    C-speed bulk coordinate reads/writes.

    Parameters
    ----------
    dsf_path : str
    mesh_obj : bpy.types.Object  (MESH)
    shape_key_name : str | None
    value : float                shape-key dial value to set (0..1)
    unit_scale : float           cm→m = 0.01 for standard DAZ imports
    swap_yz : bool               swap Y/Z of deltas (unrotated import)
    mirror_x : bool              negate X of deltas
    reset_to_basis : bool        if the key already exists, reset its
                                 coords to Basis before applying (idempotent)

    Returns
    -------
    dict
    """
    if mesh_obj.type != 'MESH':
        raise TypeError("mesh_obj must be a MESH object")

    # ---- 0. Load file ------------------------------------------------
    with open(dsf_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    modifiers = data.get("modifier_library")
    if not modifiers:
        raise ValueError(f"No 'modifier_library' in {dsf_path}")

    if shape_key_name is None:
        shape_key_name = os.path.splitext(os.path.basename(dsf_path))[0]

    # ---- 1. Ensure shape-key infrastructure --------------------------
    mesh_data = mesh_obj.data
    if mesh_data.shape_keys is None:
        mesh_obj.shape_key_add(name="Basis", from_mix=False)

    key_blocks = mesh_data.shape_keys.key_blocks
    n_verts = len(mesh_data.vertices)
    total_co = n_verts * 3

    # ---- 2. Create or fetch the target shape key ---------------------
    existing = key_blocks.get(shape_key_name)
    if existing is None:
        sk = mesh_obj.shape_key_add(name=shape_key_name, from_mix=False)
    else:
        sk = existing

    # ---- 3. Bulk-read Basis coordinates into a NumPy array -----------
    # This is the key perf win: one C call for the whole mesh.
    basis_co = np.empty(total_co, dtype=np.float32)
    key_blocks[0].data.foreach_get("co", basis_co)
    basis_co = basis_co.reshape(n_verts, 3)

    # Start the target key from Basis (fast bulk copy)
    if reset_to_basis or existing is None:
        work_co = basis_co.copy()
    else:
        work_co = np.empty(total_co, dtype=np.float32)
        sk.data.foreach_get("co", work_co)
        work_co = work_co.reshape(n_verts, 3)

    # ---- 4. Decode + accumulate all modifiers ------------------------
    # Fancy-indexed scatter via `np.add.at` is the fastest way to
    # accumulate sparse deltas without a Python loop.
    total_deltas = 0
    for mod in modifiers:
        if "deltas" not in mod or "vertex_count" not in mod:
            continue

        indices, deltas = _decode_deltas_fast(mod)
        if indices is None:
            continue

        # Filter out-of-range indices once
        valid = (indices >= 0) & (indices < n_verts)
        if not np.all(valid):
            indices = indices[valid]
            deltas = deltas[valid]

        # Axis / unit conversions — vectorised
        if swap_yz:
            deltas = deltas[:, [0, 2, 1]]
        if mirror_x:
            deltas[:, 0] = -deltas[:, 0]
        if unit_scale != 1.0:
            deltas = deltas * np.float32(unit_scale)

        # Scatter-add into work_co.
        # np.add.at handles duplicate indices correctly (unlike work_co[i] += d).
        np.add.at(work_co, indices, deltas)

        total_deltas += indices.size

    # ---- 5. Bulk-write the result back to the shape key --------------
    sk.data.foreach_set("co", work_co.astype(np.float32).ravel())
    sk.value = value

    # ---- 6. Tag update ------------------------------------------------
    mesh_data.update()
    mesh_obj.update_tag()
    bpy.context.view_layer.update()

    summary = {
        "shape_key": shape_key_name,
        "vertex_count": n_verts,
        "deltas_applied": total_deltas,
    }
    print(f"[DSF] Applied vertex morph → shape key '{shape_key_name}': {summary}")
    return summary