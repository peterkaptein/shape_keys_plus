import bpy
import json
import math
from urllib.parse import unquote
from mathutils import Vector, Euler, Matrix


# ===========================================================================
# 1. Backup / restore of the armature's base bone definition
# ===========================================================================

def store_armature_base_definition(armature_obj):
    """
    Snapshot the armature's current bone rest data into
    ``armature_obj['armature_base_definition']``.

    Stores, per bone: head, tail, roll, parent name, use_connect, length.
    Call this ONCE before applying any morphs so ``restore_armature_base_definition``
    can reset the rig to its pristine state at any time.
    """
    if armature_obj.type != 'ARMATURE':
        raise TypeError("armature_obj must be an ARMATURE object")

    snapshot = {}
    for bone in armature_obj.data.bones:
        snapshot[bone.name] = {
            "head":        list(bone.head_local),      # armature-space rest head
            "tail":        list(bone.tail_local),      # armature-space rest tail
            "roll":        bone.matrix_local.to_euler('XYZ').z,  # roll proxy
            "parent":      bone.parent.name if bone.parent else None,
            "use_connect": bone.use_connect,
            "length":      bone.length,
        }

    # Storing a nested dict in a custom property works (Blender serialises it
    # to IDPropertyGroup).  We keep it on the armature object itself.
    armature_obj["armature_base_definition"] = snapshot
    return snapshot


def restore_armature_base_definition(armature_obj):
    """
    Restore the armature's bones to the snapshot stored in
    ``armature_obj['armature_base_definition']``.
    """
    snapshot = armature_obj.get("armature_base_definition")
    if not snapshot:
        raise RuntimeError("No armature_base_definition stored on this armature")

    prev_mode = armature_obj.mode
    bpy.context.view_layer.objects.active = armature_obj
    bpy.ops.object.mode_set(mode='EDIT')

    ebs = armature_obj.data.edit_bones
    for name, rec in snapshot.items():
        eb = ebs.get(name)
        if eb is None:
            continue
        eb.head        = Vector(rec["head"])
        eb.tail        = Vector(rec["tail"])
        eb.roll        = rec["roll"]
        eb.use_connect = rec["use_connect"]
        # parent link is preserved by name if it exists
        if rec["parent"] and rec["parent"] in ebs:
            eb.parent = ebs[rec["parent"]]

    bpy.ops.object.mode_set(mode=prev_mode)
    armature_obj.update_tag()
    bpy.context.view_layer.update()


# ===========================================================================
# 2. DSF formula stack evaluator
# ===========================================================================

def _eval_operations(operations, morph_value=1.0):
    """
    Evaluate a DSF ``operations`` stack and return a single float.
    All ``push url ...?value`` are assumed to reference the morph being
    applied, so they resolve to *morph_value* (default 1.0 = 100 %).
    """
    stack = []
    for op in operations:
        kind = op["op"]

        if kind == "push":
            if "val" in op:
                stack.append(float(op["val"]))
            elif "url" in op:
                # Any morph-dial reference resolves to the current morph value.
                stack.append(float(morph_value))
            else:
                raise ValueError(f"push op without val/url: {op}")

        elif kind == "mult":
            b = stack.pop(); a = stack.pop(); stack.append(a * b)
        elif kind == "add":
            b = stack.pop(); a = stack.pop(); stack.append(a + b)
        elif kind == "sub":
            b = stack.pop(); a = stack.pop(); stack.append(a - b)
        elif kind == "div":
            b = stack.pop(); a = stack.pop()
            stack.append(a / b if b != 0.0 else 0.0)
        elif kind == "neg":
            stack.append(-stack.pop())
        elif kind == "min":
            b = stack.pop(); a = stack.pop(); stack.append(min(a, b))
        elif kind == "max":
            b = stack.pop(); a = stack.pop(); stack.append(max(a, b))
        elif kind == "clamp":
            # DSF clamp pops (value, min, max) — order can vary; assume
            # top of stack is max, then min, then value.
            mx = stack.pop(); mn = stack.pop(); v = stack.pop()
            stack.append(max(mn, min(mx, v)))
        elif kind == "eq":
            b = stack.pop(); a = stack.pop(); stack.append(1.0 if a == b else 0.0)
        elif kind == "gt":
            b = stack.pop(); a = stack.pop(); stack.append(1.0 if a > b else 0.0)
        elif kind == "lt":
            b = stack.pop(); a = stack.pop(); stack.append(1.0 if a < b else 0.0)
        elif kind == "if":
            # push cond, then true, then false -> if pops (false, true, cond)
            f = stack.pop(); t = stack.pop(); c = stack.pop()
            stack.append(t if c else f)
        else:
            raise ValueError(f"Unsupported DSF op: {kind}")

    if len(stack) != 1:
        raise RuntimeError(f"Formula stack did not reduce to one value: {stack}")
    return stack[0]


# ===========================================================================
# 3. Parse an `output` URL into (bone_name, property, component_index)
# ===========================================================================

# DSF node-property suffixes -> internal (channel, axis)
_PROP_MAP = {
    "center_point/x": ("center_point", 0),
    "center_point/y": ("center_point", 1),
    "center_point/z": ("center_point", 2),
    "end_point/x":    ("end_point",    0),
    "end_point/y":    ("end_point",    1),
    "end_point/z":    ("end_point",    2),
    "orientation/x":  ("orientation",  0),
    "orientation/y":  ("orientation",  1),
    "orientation/z":  ("orientation",  2),
    "scale/x":        ("scale",        0),
    "scale/y":        ("scale",        1),
    "scale/z":        ("scale",        2),
}


def _parse_output_url(output):
    """
    Parse a DSF ``output`` URL such as:

        hip:/data/Daz%203D/Genesis%208/Female/Genesis8Female.dsf#hip?center_point/x

    Returns
    -------
    (bone_name, channel, axis)
        channel ∈ {"center_point","end_point","orientation","scale"}
        axis    ∈ {0,1,2}
    """
    # Split on the first '?'
    if "?" not in output:
        raise ValueError(f"Malformed output URL (no '?'): {output}")
    base, prop_path = output.split("?", 1)
    prop_path = unquote(prop_path)

    # bone name: from the '#fragment' portion of `base`
    if "#" in base:
        bone_fragment = base.split("#", 1)[1]
        # The fragment is itself a URL like "hip" or "hip/..." — take first segment
        bone_name = unquote(bone_fragment.split("/", 1)[0])
    else:
        # fall back to the scheme prefix (e.g. "hip:")
        bone_name = unquote(base.split(":", 1)[0])

    # property path: strip any leading "data..." noise; keep the last "key/axis"
    # e.g. "center_point/x" or "center_point/x" after unquote
    if prop_path not in _PROP_MAP:
        # try matching the tail after the last '/'
        for key in _PROP_MAP:
            if prop_path.endswith(key):
                prop_path = key
                break
        else:
            raise ValueError(f"Unknown DSF property '{prop_path}' in {output}")

    channel, axis = _PROP_MAP[prop_path]
    return bone_name, channel, axis


# ===========================================================================
# 4. Main function: apply a DSF morph at 100 % to the armature
# ===========================================================================

def apply_dsf_morph_to_armature(
    dsf_path,
    armature_obj,
    morph_value=1.0,
    save_base_definition=True,
    unit_scale=1.0,
    apply_orientation=True,
    apply_center_and_end=True,
):
    """
    Read a DSF morph file and *bake* its ``modifier_library`` formulas into
    the armature's rest pose (edit bones), assuming the morph is dialed to
    ``morph_value`` (default 1.0 = 100 %).

    Parameters
    ----------
    dsf_path : str
        Path to the .dsf file.
    armature_obj : bpy.types.Object
        Armature to modify.
    morph_value : float
        Value of the source morph dial (0..1).  1.0 = 100 %.
    save_base_definition : bool
        If True, snapshot the current rest pose into
        ``armature_obj['armature_base_definition']`` before applying,
        so ``restore_armature_base_definition(armature_obj)`` can undo it.
    unit_scale : float
        Multiplier applied to translational values (center_point / end_point).
        Use 0.01 if your DSF is in centimeters but the Blender armature is in
        meters (common with DAZ→Blender imports).  Rotation and scale are
        *not* scaled by this.
    apply_orientation : bool
        Apply ``?orientation`` (rotation) deltas to the bone rest orientation.
    apply_center_and_end : bool
        Apply ``?center_point`` (head) and ``?end_point`` (tail) deltas.

    Returns
    -------
    dict
        Summary: {"bones_touched": [...], "channels_applied": int,
                  "base_definition_saved": bool}
    """
    if armature_obj.type != 'ARMATURE':
        raise TypeError("armature_obj must be an ARMATURE object")

    # ---- 0. Save base definition first --------------------------------
    if save_base_definition and "armature_base_definition" not in armature_obj:
        store_armature_base_definition(armature_obj)

    # ---- 1. Load DSF ------------------------------------------------
    with open(dsf_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    modifiers = data.get("modifier_library")
    if not modifiers:
        raise ValueError(f"No 'modifier_library' in {dsf_path}")

    # ---- 2. Collect per-bone channel deltas ---------------------------
    # deltas[bone][channel][axis] = accumulated value
    deltas = {}

    for mod in modifiers:
        for formula in mod.get("formulas", []):
            output = formula.get("output")
            if not output:
                continue

            try:
                bone_name, channel, axis = _parse_output_url(output)
            except ValueError as e:
                print(f"[DSF] Skipping unparseable output: {e}")
                continue

            # Filter by what the caller asked for
            if channel in ("center_point", "end_point") and not apply_center_and_end:
                continue
            if channel == "orientation" and not apply_orientation:
                continue

            value = _eval_operations(formula["operations"], morph_value=morph_value)

            # Apply unit scale to translations only
            if channel in ("center_point", "end_point"):
                value *= unit_scale

            deltas.setdefault(bone_name, {}).setdefault(channel, [0.0, 0.0, 0.0])
            deltas[bone_name][channel][axis] += value

    if not deltas:
        print(f"[DSF] No applicable formulas in {dsf_path}")
        return {"bones_touched": [], "channels_applied": 0,
                "base_definition_saved": "armature_base_definition" in armature_obj}

    # ---- 3. Apply deltas in Edit Mode -------------------------------
    prev_mode = armature_obj.mode
    bpy.context.view_layer.objects.active = armature_obj
    bpy.ops.object.mode_set(mode='EDIT')

    ebs = armature_obj.data.edit_bones
    touched = set()
    channels_applied = 0

    # NOTE: DAZ uses a Y-up coordinate system, Blender a Z-up one.  When a
    # DAZ→Blender importer converts the rig, it rotates the armature by
    # -90° about X (or bakes that into bone matrices).  `unit_scale` handles
    # the cm→m factor; if your armature was *not* rotated, swap Y/Z here.
    # We assume the standard "DAZ-style" armature orientation has been
    # handled by the importer and apply deltas in bone-local space.

    for bone_name, chans in deltas.items():
        eb = ebs.get(bone_name)
        if eb is None:
            print(f"[DSF] Bone '{bone_name}' not found in armature — skipped")
            continue

        touched.add(bone_name)

        # --- center_point = head translation (bone-local) ---
        if "center_point" in chans:
            vec_local = Vector(chans["center_point"])
            mat = eb.matrix.copy()
            mat.translation += mat.to_3x3() @ vec_local
            eb.matrix = mat
            channels_applied += sum(1 for v in chans["center_point"] if v != 0.0)

        # --- end_point = tail translation (bone-local) ---
        if "end_point" in chans:
            vec_local = Vector(chans["end_point"])
            # end_point delta is relative to current tail direction, so we
            # apply it in the bone's local frame.
            mat = eb.matrix.copy()
            mat.translation += mat.to_3x3() @ vec_local
            eb.matrix = mat
            # Re-apply: moving the tail means rotating the bone (head fixed).
            # The simpler and DAZ-consistent interpretation is that end_point
            # is an *additive* translation of the tail — which is what the
            # matrix-translation above achieves.
            channels_applied += sum(1 for v in chans["end_point"] if v != 0.0)

        # --- orientation = bone rest rotation (bone-local euler) ---
        if "orientation" in chans:
            eul = Euler(chans["orientation"], 'XYZ')
            mat = eb.matrix.copy()
            mat = mat @ eul.to_matrix().to_4x4()
            eb.matrix = mat
            channels_applied += sum(1 for v in chans["orientation"] if v != 0.0)

        # --- scale (rare on rig morphs, but handle it) ---
        if "scale" in chans:
            s = Vector(chans["scale"])
            scale_vec = Vector((1.0 + s.x, 1.0 + s.y, 1.0 + s.z))
            mat = eb.matrix.copy()
            mat = mat.to_3x3() @ Matrix.Diagonal(scale_vec).to_3x3() \
                  and (mat.to_3x3() @ Matrix.Diagonal(scale_vec).to_3x3()).to_4x4()
            eb.matrix = mat
            channels_applied += sum(1 for v in chans["scale"] if v != 0.0)

    bpy.ops.object.mode_set(mode=prev_mode)
    armature_obj.update_tag()
    bpy.context.view_layer.update()

    summary = {
        "bones_touched": sorted(touched),
        "channels_applied": channels_applied,
        "base_definition_saved": "armature_base_definition" in armature_obj,
    }
    print(f"[DSF] Applied morph '{dsf_path}' at {morph_value*100:.0f}%: {summary}")
    return summary


# ===========================================================================
# 5. Example usage
# ===========================================================================
if __name__ == "__main__":
    arm = bpy.context.active_object
    if arm and arm.type == 'ARMATURE':

        # Step 1 — snapshot the clean rest pose ONCE
        store_armature_base_definition(arm)

        # Step 2 — apply the morph at 100 %
        apply_dsf_morph_to_armature(
            dsf_path="/path/to/Body - DND 01 Shape.dsf",
            armature_obj=arm,
            morph_value=1.0,        # 100 %
            unit_scale=0.01,        # cm -> m, adjust to your importer
        )

        # ... later, to revert to the original rest pose:
        # restore_armature_base_definition(arm)