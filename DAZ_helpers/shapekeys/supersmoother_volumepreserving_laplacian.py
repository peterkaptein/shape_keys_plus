import bpy
import bmesh
from mathutils import Vector, Matrix


# ---------------------------------------------------------------------------
# Helpers — calculations
# ---------------------------------------------------------------------------

def _signed_volume(pcoords, face_subset, face_verts, reference_point):
    """Signed volume of a patch of faces relative to a fixed reference point."""
    vol = 0.0
    for fi in face_subset:
        pts = [pcoords[i] for i in face_verts[fi]]
        if len(pts) < 3:
            continue
        area = 0.0
        for k in range(1, len(pts) - 1):
            area += 0.5 * (pts[k] - pts[0]).cross(pts[k + 1] - pts[0]).length
        n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        n = n.normalized() if n.length > 1e-12 else Vector((0, 0, 1))
        fc = sum(pts, Vector((0, 0, 0))) / len(pts)
        vol += (1.0 / 3.0) * n.dot(fc - reference_point) * area
    return vol


def calculate_volume_loss_region(orig_posed, posed, face_verts, region_face_indices):
    """Volume lost (positive) by the smoothing-area faces. Fixed reference."""
    if not region_face_indices:
        return 0.0, Vector((0, 0, 0))
    ref = Vector((0, 0, 0))
    n = 0
    for fi in region_face_indices:
        for vi in face_verts[fi]:
            ref += orig_posed[vi]
            n += 1
    ref /= max(1, n)
    before = _signed_volume(orig_posed, region_face_indices, face_verts, ref)
    after = _signed_volume(posed, region_face_indices, face_verts, ref)
    return before - after, ref


def compute_area(face_verts, face_indices, posed):
    total = 0.0
    for fi in face_indices:
        pts = [posed[i] for i in face_verts[fi]]
        if len(pts) < 3:
            continue
        for k in range(1, len(pts) - 1):
            total += 0.5 * (pts[k] - pts[0]).cross(pts[k + 1] - pts[0]).length
    return total


def compute_face_normals_posed(face_verts, posed):
    normals = []
    for fv in face_verts:
        pts = [posed[i] for i in fv]
        if len(pts) >= 3:
            n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            n = n.normalized() if n.length > 1e-12 else Vector((0, 0, 1))
        else:
            n = Vector((0, 0, 1))
        normals.append(n)
    return normals


def compute_vertex_normals_posed(face_verts, face_normals, n_verts):
    vn = [Vector((0, 0, 0)) for _ in range(n_verts)]
    for fi, fv in enumerate(face_verts):
        fn = face_normals[fi]
        for vi in fv:
            vn[vi] += fn
    for i in range(n_verts):
        if vn[i].length > 1e-12:
            vn[i].normalize()
    return vn


def calculate_expansion_distance(volume_lost, band_area, region_area, n_band, n_region):
    """
    Per-vertex normal expansion distance for the whole expansion band.
    Even distribution: d = ΔV / A_band.
    Fallback (thin band with no complete faces): d = ΔV·(N_region/N_band)/A_region.
    """
    if n_band <= 0:
        return 0.0
    if band_area > 1e-9:
        return volume_lost / band_area
    if region_area > 1e-9:
        return volume_lost * (n_region / max(1, n_band)) / region_area
    return 0.0


def apply_expansion(posed, band_vertices, vertex_normals, distance):
    """Push EVERY expansion-band vertex along its posed normal by `distance`."""
    moved = set()
    if abs(distance) < 1e-12:
        return moved
    for i in band_vertices:
        n = vertex_normals[i]
        if n.length_squared > 1e-12:
            posed[i] = posed[i] + n * distance
            moved.add(i)
    return moved


def _build_deform_inverse_posed(obj, depsgraph, n_verts):
    """Per-vertex 4x4 inverse deformation (posed -> rest), LBS approximation."""
    arm_mods = [m for m in obj.modifiers if m.type == 'ARMATURE']
    arm_objs = [m.object for m in arm_mods
                if m.object is not None and m.use_vertex_groups]
    if not arm_objs:
        return [Matrix.Identity(4)] * n_verts, False

    bone_inv = {}
    for arm in arm_objs:
        arm_eval = arm.evaluated_get(depsgraph)
        arm_world = arm.matrix_world
        arm_world_inv = arm_world.inverted()
        for pb in arm.pose.bones:
            name = pb.name
            rest_local = arm.data.bones[name].matrix_local
            pose_local = arm_world_inv @ (arm_world @ arm_eval.pose.bones[name].matrix)
            bone_inv[name] = (pose_local @ rest_local.inverted()).inverted()

    group_names = {vg.index: vg.name for vg in obj.vertex_groups}
    deform_inv = []
    any_deform = False
    for v in obj.data.vertices:
        acc = Matrix(((0, 0, 0, 0), (0, 0, 0, 0),
                      (0, 0, 0, 0), (0, 0, 0, 0)))
        total_w = 0.0
        for g in v.groups:
            gname = group_names.get(g.group)
            if gname is None:
                continue
            inv = bone_inv.get(gname)
            if inv is None or g.weight <= 0.0:
                continue
            w = g.weight
            for r in range(4):
                for c in range(4):
                    acc[r][c] += inv[r][c] * w
            total_w += w
        if total_w > 0.0:
            for r in range(4):
                for c in range(4):
                    acc[r][c] /= total_w
            deform_inv.append(acc)
            any_deform = True
        else:
            deform_inv.append(Matrix.Identity(4))
    return deform_inv, any_deform


# ---------------------------------------------------------------------------
# Main function
# ---------------------------------------------------------------------------

def smooth_laplacian_volume_preserving(
    obj,
    vertex_group_name,
    shape_key_name=None,
    new_key_name=None,
    smoothing_factor=0.5,
    iterations=5,
    smooth_threshold=0.65,
    ignore_threshold=0.1,
    frame=None,
    preserve_volume=True,
):
    """
    Laplacian-smooth the vertex-group area ABOVE `smooth_threshold` in posed
    space, and expand the band BETWEEN `ignore_threshold` and
    `smooth_threshold` along posed normals to restore the lost volume.
    Vertices BELOW `ignore_threshold` are untouched.

    Parameters
    ----------
    obj : bpy.types.Object
    vertex_group_name : str
    shape_key_name : str or None
        Existing key to add the delta to. If None, uses the selected/active
        key, or creates a new key.
    new_key_name : str or None
        Name when a new key is created.
    smoothing_factor : float
        Laplacian factor.
    iterations : int
        Laplacian passes.
    smooth_threshold : float
        Weight above this = smoothing area. Default 0.85.
    ignore_threshold : float
        Weight at/below this = ignored. Band is ignore < w <= smooth. Default 0.05.
    frame : int or None
    preserve_volume : bool
        If True, expand the band to restore volume lost by smoothing.

    Returns
    -------
    dict with 'smooth_vertices', 'expand_vertices', 'moved_vertices',
              'volume_lost', 'expansion_distance', 'target',
              'created_new', 'has_deformation'.
    """
    if obj.type != 'MESH':
        raise TypeError("obj must be a MESH object")
    vg = obj.vertex_groups.get(vertex_group_name)
    if vg is None:
        raise ValueError(f"Vertex group '{vertex_group_name}' not found")
    vg_index = vg.index

    n_verts = len(obj.data.vertices)

    # ---- shape keys / target ----
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis", from_mix=False)
    key_blocks = obj.data.shape_keys.key_blocks
    ref_key = obj.data.shape_keys.reference_key

    created_new = False
    if shape_key_name is not None:
        target_key = key_blocks.get(shape_key_name)
        if target_key is None:
            raise ValueError(f"Shape key '{shape_key_name}' not found")
        if target_key == ref_key:
            raise ValueError("Cannot modify the Basis shape key")
    else:
        idx = obj.active_shape_key_index
        target_key = None
        if 0 <= idx < len(key_blocks) and key_blocks[idx] != ref_key:
            target_key = key_blocks[idx]
        if target_key is None:
            base_name = new_key_name or f"SmoothRegion_f{bpy.context.scene.frame_current}"
            existing = key_blocks.get(base_name)
            if existing is not None:
                obj.shape_key_remove(existing)
            target_key = obj.shape_key_add(name=base_name, from_mix=False)
            target_key.relative_key = ref_key
            target_key.value = 1.0
            for i in range(n_verts):
                target_key.data[i].co = ref_key.data[i].co.copy()
            created_new = True

    # ---- weights ----
    weight = [0.0] * n_verts
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group == vg_index:
                weight[v.index] = g.weight
                break

    smooth_verts = [i for i in range(n_verts) if weight[i] > smooth_threshold]
    expand_verts = [i for i in range(n_verts)
                    if ignore_threshold < weight[i] <= smooth_threshold]
    smooth_set = set(smooth_verts)
    expand_set = set(expand_verts)

    if not smooth_verts:
        return {"smooth_vertices": 0, "expand_vertices": len(expand_verts),
                "moved_vertices": 0, "volume_lost": 0.0,
                "expansion_distance": 0.0, "target": target_key.name,
                "created_new": created_new, "has_deformation": False}

    if frame is not None:
        bpy.context.scene.frame_set(frame)

    # ---- topology (rest mesh) ----
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    adjacency = [None] * n_verts
    for v in bm.verts:
        adjacency[v.index] = [e.other_vert(v).index for e in v.link_edges]
    face_verts = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()

    smooth_face_indices = [fi for fi, fv in enumerate(face_verts)
                           if all(vi in smooth_set for vi in fv)]
    expand_face_indices = [fi for fi, fv in enumerate(face_verts)
                           if all(vi in expand_set for vi in fv)]

    # ---- posed coordinates ----
    depsgraph = bpy.context.evaluated_depsgraph_get()
    obj_eval = obj.evaluated_get(depsgraph)
    ev_mesh = obj_eval.to_mesh()
    try:
        if len(ev_mesh.vertices) != n_verts:
            raise RuntimeError(
                f"Evaluated vertex count {len(ev_mesh.vertices)} differs "
                f"from original {n_verts}; a modifier changes topology."
            )
        posed = [v.co.copy() for v in ev_mesh.vertices]
    finally:
        obj_eval.to_mesh_clear()
    orig_posed = [c.copy() for c in posed]

    # ---- Laplacian smoothing on smooth_set (posed) ----
    moved = set()
    for _ in range(max(0, int(iterations))):
        new_pos = {}
        for i in smooth_verts:
            nbrs = adjacency[i]
            if not nbrs:
                continue
            acc = Vector((0.0, 0.0, 0.0))
            for n in nbrs:
                acc += posed[n]
            avg = acc / len(nbrs)
            target = posed[i].lerp(avg, smoothing_factor)
            if (target - posed[i]).length > 1e-9:
                new_pos[i] = target
        for i, p in new_pos.items():
            posed[i] = p
            moved.add(i)

    # ---- volume preservation: expand the whole band ----
    volume_lost = 0.0
    expansion_distance = 0.0
    if preserve_volume and expand_verts and smooth_face_indices:
        # 1. Volume lost on smooth-area faces (fixed reference)
        volume_lost, _ = calculate_volume_loss_region(
            orig_posed, posed, face_verts, smooth_face_indices
        )

        # 2. Areas
        smooth_area = compute_area(face_verts, smooth_face_indices, posed)
        expand_area = compute_area(face_verts, expand_face_indices, posed)

        # 3. Per-vertex expansion distance for ALL band vertices
        expansion_distance = calculate_expansion_distance(
            volume_lost, expand_area, smooth_area,
            len(expand_verts), len(smooth_verts),
        )

        # 4. Vertex normals at post-smoothing state
        fn = compute_face_normals_posed(face_verts, posed)
        vn = compute_vertex_normals_posed(face_verts, fn, n_verts)

        # 5. Push EVERY expand vertex along its normal
        moved_expand = apply_expansion(posed, expand_verts, vn, expansion_distance)
        moved |= moved_expand

    # ---- map posed delta -> rest space & write to target key ----
    deform_inv, has_deform = _build_deform_inverse_posed(obj, depsgraph, n_verts)
    for i in moved:
        delta_posed = posed[i] - orig_posed[i]
        if delta_posed.length_squared == 0.0:
            continue
        delta_rest = deform_inv[i].to_3x3() @ delta_posed
        target_key.data[i].co = target_key.data[i].co + delta_rest

    obj.data.update()
    obj.data.shape_keys.update_tag()

    return {
        "smooth_vertices": len(smooth_verts),
        "expand_vertices": len(expand_verts),
        "moved_vertices": len(moved),
        "volume_lost": volume_lost,
        "expansion_distance": expansion_distance,
        "target": target_key.name,
        "created_new": created_new,
        "has_deformation": has_deform,
    }