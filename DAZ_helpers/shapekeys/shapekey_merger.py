import bpy
import numpy as np


# create a function that merges all active shapekeys. 
# exclude shapekeys with drivers, shape keys set to zero 
# and shape keys that are muted. Respect the value as a multiplier. 
# Write it for high performance processing

# ===========================================================================
# Core: merge active shape keys into one, fast
# ===========================================================================

def merge_active_shape_keys(
    mesh_obj,
    merged_name="Merged",
    use_numpy=True,
    remove_merged=True,
    set_merged_value=1.0,
    value_epsilon=1e-6,
):
    """
    Merge all *active* shape keys on *mesh_obj* into a single shape key.

    A shape key is considered **active** when ALL of the following hold:
      - ``mute`` is False
      - ``value`` is not ~0 (|value| > value_epsilon)
      - it has no driver on its ``value`` property
      - it is not the Basis key (Basis is folded in as the neutral baseline)

    Each active key's ``value`` is used as a **multiplier**: the merged shape
    key stores, per vertex,
        Basis + Σ( key.value * (key.co - Basis) )

    Parameters
    ----------
    mesh_obj : bpy.types.Object
        Mesh object whose shape keys to merge.  Must be MESH with shape_keys.
    merged_name : str
        Name of the resulting shape key.
    use_numpy : bool
        Use NumPy for vectorised delta accumulation.  Strongly recommended;
        fallback path is provided for environments without NumPy.
    remove_merged : bool
        Remove the source shape keys after merging.  If False, they are kept
        but muted (so the merge is visible without duplicating the deform).
    set_merged_value : float
        Value to assign to the merged shape key.  Default 1.0.
    value_epsilon : float
        Threshold below which a key's value is treated as zero.

    Returns
    -------
    dict
        Summary: {"merged_key": name, "keys_merged": [names],
                  "keys_skipped": [{"name": str, "reason": str}],
                  "vertex_count": int}
    """
    if mesh_obj.type != 'MESH':
        raise TypeError("mesh_obj must be a MESH object")

    sk_block = mesh_obj.data.shape_keys
    if sk_block is None:
        raise ValueError("Mesh has no shape keys")

    key_blocks = sk_block.key_blocks
    n_verts = len(mesh_obj.data.vertices)

    # ---- 1. Classify keys: active vs skipped ---------------------------
    active_keys = []
    skipped = []

    # Determine which shape-key value properties have drivers.
    # fcurves / drivers are attached to the shape_keys datablock under the
    # path 'key_blocks["<name>"].value'.
    driven_paths = set()
    anim = sk_block.animation_data
    if anim and anim.drivers:
        for drv in anim.drivers:
            if drv.data_path.endswith(".value"):
                # data_path looks like: key_blocks["Foo"].value
                start = drv.data_path.find('["') + 2
                end = drv.data_path.find('"]')
                if start >= 2 and end != -1:
                    driven_paths.add(drv.data_path[start:end])

    for kb in key_blocks:
        name = kb.name

        # Basis key is always folded into the baseline; never merged itself
        if kb == key_blocks[0]:
            continue

        if kb.mute:
            skipped.append({"name": name, "reason": "muted"})
            continue

        if name in driven_paths:
            skipped.append({"name": name, "reason": "driven"})
            continue

        if abs(kb.value) <= value_epsilon:
            skipped.append({"name": name, "reason": "zero value"})
            continue

        active_keys.append(kb)

    if not active_keys:
        print("[merge_shape_keys] No active shape keys to merge")
        return {"merged_key": None, "keys_merged": [], "keys_skipped": skipped,
                "vertex_count": n_verts}

    # ---- 2. Gather coordinates -----------------------------------------
    # Basis coordinates = the mesh's base vertices (in rest position).
    # NOTE: shape key coordinates are in the same space as mesh vertices.
    basis_co = _get_basis_coords(mesh_obj, n_verts, use_numpy)

    # ---- 3. Accumulate deltas ------------------------------------------
    if use_numpy:
        try:
            merged_co = _merge_numpy(basis_co, active_keys)
        except Exception as e:
            print(f"[merge_shape_keys] NumPy path failed ({e}); falling back")
            merged_co = _merge_python(basis_co, active_keys, n_verts)
    else:
        merged_co = _merge_python(basis_co, active_keys, n_verts)

    # ---- 4. Create the merged shape key --------------------------------
    # Remove a pre-existing merged key of the same name so re-running is safe
    existing = key_blocks.get(merged_name)
    if existing is not None:
        mesh_obj.shape_key_remove(existing)

    merged_kb = mesh_obj.shape_key_add(name=merged_name, from_mix=False)
    merged_kb.value = set_merged_value

    # Fast assignment of the pre-computed coordinates
    if use_numpy:
        _write_key_coords_numpy(merged_kb, merged_co)
    else:
        _write_key_coords_python(merged_kb, merged_co, n_verts)

    # ---- 5. Handle source keys -----------------------------------------
    if remove_merged:
        # Remove in reverse order to keep indices stable
        for kb in reversed(active_keys):
            mesh_obj.shape_key_remove(kb)
    else:
        # Mute them so the merged deform is visible without duplication
        for kb in active_keys:
            kb.mute = True
            kb.value = 0.0

    # ---- 6. Tag update --------------------------------------------------
    mesh_obj.data.update()
    mesh_obj.update_tag()
    bpy.context.view_layer.update()

    summary = {
        "merged_key": merged_name,
        "keys_merged": [kb.name for kb in active_keys],
        "keys_skipped": skipped,
        "vertex_count": n_verts,
    }
    print(f"[merge_shape_keys] {summary}")
    return summary


# ===========================================================================
# NumPy fast path
# ===========================================================================

def _get_basis_coords(mesh_obj, n_verts, use_numpy):
    """Return Basis coordinates as either a (n,3) ndarray or a flat list."""
    if use_numpy:
        arr = np.empty(n_verts * 3, dtype=np.float32)
        # Read the Basis shape key coordinates in one shot
        basis = mesh_obj.data.shape_keys.key_blocks[0]
        basis.data.foreach_get("co", arr)
        return arr.reshape(n_verts, 3)
    else:
        basis = mesh_obj.data.shape_keys.key_blocks[0]
        out = [0.0] * (n_verts * 3)
        basis.data.foreach_get("co", out)
        return out


def _merge_numpy(basis_co, active_keys):
    """
    Vectorised merge:  merged = basis + Σ value_i * (key_i - basis)

    basis_co : (n,3) float32 ndarray
    """
    n_verts = basis_co.shape[0]
    # Accumulator: delta from basis
    delta = np.zeros((n_verts, 3), dtype=np.float32)

    buf = np.empty(n_verts * 3, dtype=np.float32)
    for kb in active_keys:
        kb.data.foreach_get("co", buf)
        key_co = buf.reshape(n_verts, 3)
        # key - basis, scaled by the key's value
        delta += (key_co - basis_co) * np.float32(kb.value)

    return basis_co + delta


def _write_key_coords_numpy(kb, co_array):
    """Write an (n,3) ndarray into a shape key in one call."""
    kb.data.foreach_set("co", co_array.astype(np.float32).ravel())


# ===========================================================================
# Pure-Python fallback (still uses foreach_get/set for speed)
# ===========================================================================

def _merge_python(basis_co, active_keys, n_verts):
    """
    Pure-Python merge.  ``basis_co`` is a flat list of floats (3*n_verts).
    """
    # Accumulator as a flat list
    delta = [0.0] * (n_verts * 3)
    buf = [0.0] * (n_verts * 3)

    for kb in active_keys:
        kb.data.foreach_get("co", buf)
        v = kb.value
        for i in range(n_verts * 3):
            delta[i] += (buf[i] - basis_co[i]) * v

    return [basis_co[i] + delta[i] for i in range(n_verts * 3)]


def _write_key_coords_python(kb, co_list, n_verts):
    kb.data.foreach_set("co", co_list)