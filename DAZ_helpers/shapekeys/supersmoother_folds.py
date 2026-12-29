import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

from .supersmoother_volumepreserving_laplacian import smooth_laplacian_volume_preserving

# =============================================================================
# Calculation helpers
# =============================================================================


def compute_face_centers_normals_posed(face_verts, posed):
    """Face center and outward normal for each face in posed coordinates."""
    centers = []
    normals = []
    for fv in face_verts:
        pts = [posed[i] for i in fv]
        c = sum(pts, Vector((0, 0, 0))) / len(pts)
        if len(pts) >= 3:
            n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            n = n.normalized() if n.length > 1e-12 else Vector((0, 0, 1))
        else:
            n = Vector((0, 0, 1))
        centers.append(c)
        normals.append(n)
    return centers, normals


def compute_vertex_normals_posed(face_verts, face_normals, n_verts):
    """Average the posed face normals at each vertex."""
    vn = [Vector((0, 0, 0)) for _ in range(n_verts)]
    for fi, fv in enumerate(face_verts):
        fn = face_normals[fi]
        for vi in fv:
            vn[vi] += fn
    for i in range(n_verts):
        if vn[i].length > 1e-12:
            vn[i].normalize()
    return vn


def find_divergent_face_pairs_posed(
    face_indices,
    centers,
    normals,
    divergence_deg=90.0,
    max_pair_distance=None,
):
    """
    Find pairs of faces whose normals diverge (angle > divergence_deg).
    Uses a KD-tree over face centers for proximity pairing.
    Returns a list of (face_a_index, face_b_index) into face_indices.
    """
    if len(face_indices) < 2:
        return []
    cos_thresh = math.cos(math.radians(divergence_deg))
    kd = KDTree(len(face_indices))
    for k, fi in enumerate(face_indices):
        kd.insert(centers[fi], k)
    kd.balance()

    pairs = []
    used = set()
    for k, fi in enumerate(face_indices):
        if k in used:
            continue
        chosen = None
        for co, j, dist in kd.find_n(centers[fi], min(8, len(face_indices))):
            if j == k:
                continue
            if max_pair_distance is not None and dist > max_pair_distance:
                continue
            fj = face_indices[j]
            if normals[fi].dot(normals[fj]) < cos_thresh:
                chosen = (j, dist)
                break
        if chosen is None:
            best_dist, best_j = float("inf"), -1
            for j in range(len(face_indices)):
                if j == k:
                    continue
                fj = face_indices[j]
                d = (centers[fj] - centers[fi]).length
                if max_pair_distance is not None and d > max_pair_distance:
                    continue
                if normals[fi].dot(normals[fj]) < cos_thresh and d < best_dist:
                    best_dist, best_j = d, j
            if best_j >= 0:
                chosen = (best_j, best_dist)
        if chosen is not None:
            j, _ = chosen
            if j not in used:
                pairs.append((k, j))
                used.add(k)
                used.add(j)
    return pairs


def compute_midpoint(center_a, center_b):
    """Midpoint between two face centers."""
    return (center_a + center_b) * 0.5


def project_to_surface(point, bvh):
    """Nearest point on the posed surface via BVH. Returns the point or the input if no hit."""
    loc, _n, _idx, _dist = bvh.find_nearest(point)
    return loc if loc is not None else point


def calculate_volume_loss(orig_posed, posed, face_verts, preserve_face_indices):
    """
    Signed volume difference over the preserve-area faces:
      ΔV = V_orig - V_now
    Positive ΔV = volume lost (region shrank).
    """
    if not preserve_face_indices:
        return 0.0
    # Reference centroid
    centroid = Vector((0, 0, 0))
    count = 0
    for fi in preserve_face_indices:
        for vi in face_verts[fi]:
            centroid += orig_posed[vi] if count % 2 == 0 else posed[vi]
            count += 1
    if count == 0:
        return 0.0
    centroid /= count

    def signed_vol(pcoords):
        vol = 0.0
        for fi in preserve_face_indices:
            fv = face_verts[fi]
            pts = [pcoords[i] for i in fv]
            if len(pts) < 3:
                continue
            area = 0.0
            for k in range(1, len(pts) - 1):
                area += 0.5 * (pts[k] - pts[0]).cross(pts[k + 1] - pts[0]).length
            n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            n = n.normalized() if n.length > 1e-12 else Vector((0, 0, 1))
            fc = sum(pts, Vector((0, 0, 0))) / len(pts)
            vol += (1.0 / 3.0) * n.dot(fc - centroid) * area
        return vol

    return signed_vol(orig_posed) - signed_vol(posed)


def compute_preserve_area(face_verts, preserve_vertex_set, posed):
    """Total area of faces fully inside the preserve-area vertex set."""
    total = 0.0
    for fv in face_verts:
        if all(vi in preserve_vertex_set for vi in fv):
            pts = [posed[vi] for vi in fv]
            if len(pts) < 3:
                continue
            for k in range(1, len(pts) - 1):
                total += 0.5 * (pts[k] - pts[0]).cross(pts[k + 1] - pts[0]).length
    return total


def calculate_volume_push_distance(
    volume_loss,
    preserve_area,
    n_preserve,
    n_region,
):
    """
    Per-vertex normal push distance for preserve-area vertices.

    Even-distribution model: each preserve vertex owns `A_total / N_preserve`
    area and sweeps `d * (A_total / N_preserve)` volume. To restore
    `volume_loss`:  d = volume_loss / A_total.

    The ratio (N_preserve / N_region) is applied as a stability guard so
    that a very thin preserve band doesn't get a huge per-vertex push.
    """
    if preserve_area <= 1e-9 or n_preserve <= 0:
        return 0.0
    base = volume_loss / preserve_area
    # Clamp ratio so thin preserve bands don't blow up the push
    ratio = n_preserve / max(1, n_region)
    return base * max(0.5, min(2.0, ratio))


def apply_volume_preservation(posed, preserve_vertices, vertex_normals, push_distance):
    """Push every preserve-area vertex along its normal by push_distance."""
    moved = set()
    if abs(push_distance) < 1e-12:
        return moved
    for i in preserve_vertices:
        n = vertex_normals[i]
        if n.length_squared > 1e-12:
            posed[i] = posed[i] + n * push_distance
            moved.add(i)
    return moved


def _build_deform_inverse_posed(obj, depsgraph, n_verts):
    """
    4x4 inverse deformation matrices mapping posed deltas to rest-space
    (shape-key) deltas via linear-blend-skinning approximation.
    Use only .to_3x3() for displacements.
    """
    arm_mods = [m for m in obj.modifiers if m.type == "ARMATURE"]
    arm_objs = [
        m.object for m in arm_mods if m.object is not None and m.use_vertex_groups
    ]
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
            deform = pose_local @ rest_local.inverted()
            bone_inv[name] = deform.inverted()

    group_names = {vg.index: vg.name for vg in obj.vertex_groups}
    deform_inv = []
    any_deform = False
    for v in obj.data.vertices:
        acc = Matrix(((0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0)))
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


# =============================================================================
# Main function
# =============================================================================
import bpy
import bmesh
import math
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree


# ---------------------------------------------------------------------------
# FIXED: signed volume over a set of faces, with a FIXED reference point
# ---------------------------------------------------------------------------


def _signed_volume(pcoords, face_verts_subset, face_verts, reference_point):
    """Signed volume of a patch of faces relative to a fixed reference point."""
    vol = 0.0
    for fi in face_verts_subset:
        fv = face_verts[fi]
        pts = [pcoords[i] for i in fv]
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
    if not region_face_indices:
        return 0.0, Vector((0, 0, 0))
    ref = Vector((0, 0, 0))
    n = 0
    for fi in region_face_indices:
        for vi in face_verts[fi]:
            ref += orig_posed[vi]
            n += 1
    ref /= max(1, n)
    v_before = _signed_volume(orig_posed, region_face_indices, face_verts, ref)
    v_after = _signed_volume(posed, region_face_indices, face_verts, ref)
    return v_before - v_after, ref


def compute_band_area(face_verts, band_face_indices, posed):
    """Total area of faces fully inside the preserve band."""
    total = 0.0
    for fi in band_face_indices:
        pts = [posed[i] for i in face_verts[fi]]
        if len(pts) < 3:
            continue
        for k in range(1, len(pts) - 1):
            total += 0.5 * (pts[k] - pts[0]).cross(pts[k + 1] - pts[0]).length
    return total


def calculate_push_distance_all_preserve(
    volume_lost,
    band_area,
    region_area,
    n_band,
    n_region,
):
    """
    Per-vertex normal displacement for EVERY preserve-band vertex.

    Even-distribution model: each band vertex owns A_band/N_band area and
    sweeps d * (A_band/N_band) volume. To restore volume_lost:
        d = volume_lost / A_band
    Fallback when the band has no fully-inside faces (thin band):
        d = volume_lost * (N_region / max(1, N_band)) / A_region
    """
    if n_band <= 0:
        return 0.0
    if band_area > 1e-9:
        return volume_lost / band_area
    # thin band: no complete faces; distribute by vertex-count ratio
    if region_area > 1e-9:
        return volume_lost * (n_region / max(1, n_band)) / region_area
    return 0.0


def compute_region_area(face_verts, region_face_indices, posed):
    """Total area of the region faces (never zero if region has faces)."""
    total = 0.0
    for fi in region_face_indices:
        fv = face_verts[fi]
        pts = [posed[i] for i in fv]
        if len(pts) < 3:
            continue
        for k in range(1, len(pts) - 1):
            total += 0.5 * (pts[k] - pts[0]).cross(pts[k + 1] - pts[0]).length
    return total


def find_border_vertices(region_set, adjacency):
    """Vertices just outside the region that are adjacent to a region vertex."""
    border = set()
    for vi in region_set:
        for nb in adjacency[vi]:
            if nb not in region_set:
                border.add(nb)
    return border


# ---------------------------------------------------------------------------
# FIXED: push the border vertices toward the region centroid
# ---------------------------------------------------------------------------
def apply_volume_preservation_all(
    posed,
    preserve_vertices,
    vertex_normals,
    push_distance,
):
    """
    Push EVERY preserve-area vertex along its posed vertex normal by
    `push_distance`. Positive = outward along normal, negative = inward.
    Returns the set of vertices that actually moved.
    """
    moved = set()
    if abs(push_distance) < 1e-12:
        return moved
    for i in preserve_vertices:
        n = vertex_normals[i]
        if n.length_squared > 1e-12:
            posed[i] = posed[i] + n * push_distance
            moved.add(i)
    return moved


# ---------------------------------------------------------------------------
# Main function — updated defaults (75°, 0.8) and fixed volume preservation
# ---------------------------------------------------------------------------


def close_facing_away_faces_posed(
    obj,
    vertex_group_name,
    shape_key_name=None,
    new_key_name=None,
    divergence_deg=90.0,  # <-- new default
    steps=10,
    stopping_point=.5,
    strength=0.5,
    weight_threshold=0.8,  # <-- new default
    preserve_min_threshold=0.05,
    max_pair_distance=None,
    use_proximity=True,
    frame=None,
    preserve_volume=True,
):
    if obj.type != "MESH":
        raise TypeError("obj must be a MESH object")

    vg = obj.vertex_groups.get(vertex_group_name)
    if vg is None:
        raise ValueError(f"Vertex group '{vertex_group_name}' not found")
    vg_index = vg.index

    n_verts = len(obj.data.vertices)

    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis", from_mix=False)
    key_blocks = obj.data.shape_keys.key_blocks
    ref_key = obj.data.shape_keys.reference_key

    # ---- target key ----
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
            base_name = new_key_name or f"CloseFaces_f{bpy.context.scene.frame_current}"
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

    region_verts = find_weighted_vertices_inside_reference(
        obj, vertex_group_name, obj, weight_threshold=0.75
    )
    region_verts += [i for i in range(n_verts) if weight[i] > weight_threshold]
    preserve_verts = [
        i
        for i in range(n_verts)
        if preserve_min_threshold < weight[i] <= weight_threshold
    ]
    region_set = set(region_verts)

    if len(region_verts) < 3:
        return {
            "region_faces": 0,
            "pairs": 0,
            "moved_vertices": 0,
            "volume_lost": 0.0,
            "push_distance": 0.0,
            "has_deformation": False,
            "target": target_key.name,
            "created_new": created_new,
        }

    if frame is not None:
        bpy.context.scene.frame_set(frame)

    # ---- topology ----
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    adjacency = [None] * n_verts
    for v in bm.verts:
        adjacency[v.index] = [e.other_vert(v).index for e in v.link_edges]
    face_verts = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()

    region_face_indices = [
        fi for fi, fv in enumerate(face_verts) if all(vi in region_set for vi in fv)
    ]
    if len(region_face_indices) < 2:
        return {
            "region_faces": len(region_face_indices),
            "pairs": 0,
            "moved_vertices": 0,
            "volume_lost": 0.0,
            "push_distance": 0.0,
            "has_deformation": False,
            "target": target_key.name,
            "created_new": created_new,
        }

    # ---- posed coordinates ----
    depsgraph = bpy.context.evaluated_depsgraph_get()
    obj_eval = obj.evaluated_get(depsgraph)
    ev_mesh = obj_eval.to_mesh()
    try:
        if len(ev_mesh.vertices) != n_verts:
            raise RuntimeError(
                "Evaluated vertex count differs; modifier changes topology"
            )
        posed = [v.co.copy() for v in ev_mesh.vertices]
    finally:
        obj_eval.to_mesh_clear()
    orig_posed = [c.copy() for c in posed]

    # ---- centers/normals + divergent pairs ----
    centers, normals = compute_face_centers_normals_posed(face_verts, posed)
    pairs = find_divergent_face_pairs_posed(
        region_face_indices,
        centers,
        normals,
        divergence_deg=divergence_deg,
        max_pair_distance=max_pair_distance,
    )

    # ---- proximity BVH ----
    posed_bvh = None
    if use_proximity:
        pb = bmesh.new()
        for co in posed:
            pb.verts.new(co)
        pb.verts.ensure_lookup_table()
        for fv in face_verts:
            try:
                pb.faces.new([pb.verts[i] for i in fv])
            except ValueError:
                pass
        pb.faces.ensure_lookup_table()
        posed_bvh = BVHTree.FromBMesh(pb)
        pb.free()

    # ---- move region vertices toward pair midpoints ----
    moved = set()
    if pairs:
        accum, counts = {}, {}
        for ka, kb in pairs:
            fa, fb = region_face_indices[ka], region_face_indices[kb]
            mid = (centers[fa] + centers[fb]) * 0.5
            target = project_to_surface(mid, posed_bvh) if posed_bvh else mid
            for fi in (fa, fb):
                for vi in face_verts[fi]:
                    accum.setdefault(vi, Vector((0, 0, 0)))
                    accum[vi] += target
                    counts[vi] = counts.get(vi, 0) + 1
        
        

        # Move points
        n_steps = max(1, int(steps))
        stop=stopping_point*n_steps
        for s in range(1, n_steps + 1):
            if not s<stop:
                break
            
            fraction = min(1.0, strength * s / n_steps)
            for vi, total in accum.items():
                posed[vi] = posed[vi].lerp(total / counts[vi], fraction)
                moved.add(vi)

    # ---- volume preservation (moves ALL preserve-band vertices) ----
    volume_lost = 0.0
    push_distance = 0.0
    if preserve_volume and preserve_verts:
        # 1. Measure volume lost on the REGION faces (what actually moved)
        volume_lost, _region_centroid = calculate_volume_loss_region(
            orig_posed, posed, face_verts, region_face_indices
        )

        # 2. Band faces (fully inside preserve band) for area; fallback ratio
        preserve_set = set(preserve_verts)
        band_face_indices = [
            fi
            for fi, fv in enumerate(face_verts)
            if all(vi in preserve_set for vi in fv)
        ]
        band_area = compute_band_area(face_verts, band_face_indices, posed)
        region_area = compute_region_area(face_verts, region_face_indices, posed)

        # 3. Per-vertex push distance (signed: + outward, - inward)
        push_distance = calculate_push_distance_all_preserve(
            volume_lost,
            band_area,
            region_area,
            len(preserve_verts),
            len(region_verts),
        )

        # 4. Vertex normals in POSED space at the current state
        fn_now = compute_face_centers_normals_posed(face_verts, posed)[1]
        vn_now = compute_vertex_normals_posed(face_verts, fn_now, n_verts)

        # 5. Move ALL preserve-band vertices along their normals
        moved_band = apply_volume_preservation_all(
            posed, preserve_verts, vn_now, push_distance
        )
        moved |= moved_band

    # ---- map posed delta to rest space & write ----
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
        "region_faces": len(region_face_indices),
        "pairs": len(pairs),
        "moved_vertices": len(moved),
        "volume_lost": volume_lost,
        "push_distance": push_distance,
        "has_deformation": has_deform,
        "target": target_key.name,
        "created_new": created_new,
    }


def find_weighted_vertices_inside_reference(
    obj,
    vertex_group_name,
    reference_object,
    weight_threshold=0.6,
    frame=None,
    epsilon=1e-5,
):
    """
    Return vertex indices of `obj` that are:
      1. weight-painted above `weight_threshold` in `vertex_group_name`, and
      2. inside the closed mesh `reference_object` (posed positions).

    Parameters
    ----------
    obj : bpy.types.Object
        Mesh object.
    vertex_group_name : str
        Vertex group defining the painted area.
    reference_object : bpy.types.Object
        Mesh object whose interior defines "inside". Must be a closed mesh
        (manifold) for the inside test to be meaningful.
    weight_threshold : float
        Vertices with weight above this are considered painted.
    frame : int or None
        Frame to sample the pose at (None = current frame).
    epsilon : float
        Ray origin offset to avoid self-hits at the surface.

    Returns
    -------
    list[int]
        Vertex indices of `obj` that are weighted and inside the reference.
    """
    if obj.type != "MESH":
        raise TypeError("obj must be a MESH object")
    if reference_object is None or reference_object.type != "MESH":
        raise TypeError("reference_object must be a MESH object")

    vg = obj.vertex_groups.get(vertex_group_name)
    if vg is None:
        raise ValueError(f"Vertex group '{vertex_group_name}' not found")
    vg_index = vg.index

    n_verts = len(obj.data.vertices)

    if frame is not None:
        bpy.context.scene.frame_set(frame)

    # ---- read weights ----
    weight = [0.0] * n_verts
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group == vg_index:
                weight[v.index] = g.weight
                break

    painted = [i for i in range(n_verts) if weight[i] > weight_threshold]
    if not painted:
        return []

    # ---- build BVH of reference in WORLD space ----
    depsgraph = bpy.context.evaluated_depsgraph_get()
    ref_eval = reference_object.evaluated_get(depsgraph)
    ref_mesh = ref_eval.to_mesh()
    try:
        ref_world = reference_object.matrix_world.copy()
        ref_bm = bmesh.new()
        ref_bm.from_mesh(ref_mesh)
        ref_bm.verts.ensure_lookup_table()
        ref_bm.faces.ensure_lookup_table()
        for v in ref_bm.verts:
            v.co = ref_world @ v.co
        bmesh.ops.triangulate(ref_bm, faces=list(ref_bm.faces))
        ref_bm.faces.ensure_lookup_table()
        ref_bvh = BVHTree.FromBMesh(ref_bm)
    finally:
        ref_eval.to_mesh_clear()
        ref_bm.free()

    # ---- read POSED positions of obj (in world space) ----
    obj_eval = obj.evaluated_get(depsgraph)
    ev_mesh = obj_eval.to_mesh()
    try:
        if len(ev_mesh.vertices) != n_verts:
            raise RuntimeError(
                f"Evaluated vertex count {len(ev_mesh.vertices)} differs "
                f"from original {n_verts}; a modifier changes topology."
            )
        obj_world = obj.matrix_world.copy()
        posed_world = [obj_world @ v.co for v in ev_mesh.vertices]
    finally:
        obj_eval.to_mesh_clear()

    # ---- inside test via ray casting ----
    # Cast a ray in a fixed direction from each painted vertex; odd number
    # of hits = inside. Use two non-axis-aligned directions to avoid
    # degenerate cases where the ray is parallel to reference faces.
    directions = [
        Vector((0.577, 0.577, 0.577)),  # diagonal
        Vector((0.3, 0.7, 0.65)),  # another oblique
    ]
    dirs_normalized = [d.normalized() for d in directions]

    def is_inside(point_world):
        for d in dirs_normalized:
            origin = point_world + d * epsilon
            hits = 0
            # Cast repeatedly to count all intersections along the ray.
            # BVH.ray_cast returns the first hit; loop from the hit point
            # until no more hits (bounded).
            current_origin = origin
            current_dir = d
            max_iters = 1000
            for _ in range(max_iters):
                hit, _n, _idx, _dist = ref_bvh.ray_cast(current_origin, current_dir)
                if hit is None:
                    break
                hits += 1
                current_origin = hit + current_dir * epsilon
            if hits % 2 == 1:
                return True
            # If even, try the next direction (in case the ray grazed an edge)
        return False

    result = [i for i in painted if is_inside(posed_world[i])]
    return result
