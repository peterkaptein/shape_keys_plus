import bpy
import bmesh
import math
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import bmesh


from ...system.utils.timer import Timer
from ..utils.shapekey_functions import get_shapekey_by_name
from .preview_region import preview_selected_regions


# =============================================================================
# Optimized calculation helpers
# =============================================================================


def _read_evaluated_data(obj, depsgraph, expected_verts):
    """
    Single to_mesh() call: returns posed coords, face vertex tuples, edge pairs.
    No bmesh round-trip for topology.
    """
    obj_eval = obj.evaluated_get(depsgraph)
    me = obj_eval.to_mesh()
    try:
        if len(me.vertices) != expected_verts:
            raise RuntimeError(
                f"Evaluated vertex count {len(me.vertices)} differs "
                f"from original {expected_verts}; a modifier changes topology."
            )
        posed = [v.co.copy() for v in me.vertices]
        face_polys = [tuple(p.vertices) for p in me.polygons]
        edge_pairs = [tuple(e.vertices) for e in me.edges]
    finally:
        obj_eval.to_mesh_clear()
    return posed, me, face_polys, edge_pairs


def _compute_all_face_data(face_verts, posed):
    """
    Single pass over faces: centers, unit normals, areas.
    """
    centers = []
    normals = []
    areas = []
    for fv in face_verts:
        pts = [posed[i] for i in fv]
        n_pts = len(pts)
        c = sum(pts, Vector((0, 0, 0))) / n_pts if n_pts else Vector((0, 0, 0))
        if n_pts >= 3:
            n_raw = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            n_len = n_raw.length
            n = n_raw / n_len if n_len > 1e-12 else Vector((0, 0, 1))
        else:
            n = Vector((0, 0, 1))
        area = 0.0
        for k in range(1, n_pts - 1):
            area += 0.5 * (pts[k] - pts[0]).cross(pts[k + 1] - pts[0]).length
        centers.append(c)
        normals.append(n)
        areas.append(area)
    return centers, normals, areas


def _vertex_normals_from_face_normals(face_verts, face_normals, n_verts):
    vn = [Vector((0, 0, 0)) for _ in range(n_verts)]
    for fi, fv in enumerate(face_verts):
        fn = face_normals[fi]
        for vi in fv:
            vn[vi] += fn
    for i in range(n_verts):
        if vn[i].length > 1e-12:
            vn[i].normalize()
    return vn


def _signed_volume_from_cache(centers, normals, areas, face_subset, ref):
    vol = 0.0
    for fi in face_subset:
        vol += (1.0 / 3.0) * normals[fi].dot(centers[fi] - ref) * areas[fi]
    return vol


def _calculate_volume_loss_region(
    centers_orig,
    normals_orig,
    areas_orig,
    centers_now,
    normals_now,
    areas_now,
    face_subset,
):
    """
    Volume lost (positive = shrank) over `face_subset`, measured with a
    FIXED reference point (centroid of the original face centers).
    Uses cached face data — no recomputation.
    """
    if not face_subset:
        return 0.0, Vector((0, 0, 0))
    ref = Vector((0, 0, 0))
    for fi in face_subset:
        ref += centers_orig[fi]
    ref /= len(face_subset)
    before = _signed_volume_from_cache(
        centers_orig, normals_orig, areas_orig, face_subset, ref
    )
    after = _signed_volume_from_cache(
        centers_now, normals_now, areas_now, face_subset, ref
    )
    return before - after, ref


def _build_bvh_from_face_data(posed, face_verts):
    """BVH from already-extracted posed coords and face tuples (triangulated)."""
    bm = bmesh.new()
    for co in posed:
        bm.verts.new(co)
    bm.verts.ensure_lookup_table()
    for fv in face_verts:
        try:
            bm.faces.new([bm.verts[i] for i in fv])
        except ValueError:
            pass
    bm.faces.ensure_lookup_table()
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def _find_divergent_face_pairs(
    face_indices,
    centers,
    normals,
    divergence_deg=75.0,
    max_pair_distance=None,
):
    """
    Binned divergent-face pairing. KD nearest (up to 16) first; fallback
    scans ONLY the normal bins that diverge from the current face.
    """
    if len(face_indices) < 2:
        return []
    cos_thresh = math.cos(math.radians(divergence_deg))
    n = len(face_indices)

    # KD-tree over face centers
    kd = KDTree(n)
    for k, fi in enumerate(face_indices):
        kd.insert(centers[fi], k)
    kd.balance()

    # Angular binning: 8x8 grid over the unit-normal sphere.
    # Each face goes into one bin. Divergent search only inspects bins whose
    # representative normal diverges from the current face.
    bin_count = 8
    normal_bins = [[] for _ in range(bin_count * bin_count)]

    def bin_idx(nv):
        bx = int((nv.x * 0.5 + 0.5) * bin_count)
        by = int((nv.y * 0.5 + 0.5) * bin_count)
        bx = min(bin_count - 1, max(0, bx))
        by = min(bin_count - 1, max(0, by))
        return bx * bin_count + by

    for k, fi in enumerate(face_indices):
        normal_bins[bin_idx(normals[fi])].append(k)

    # Representative normal per non-empty bin
    bin_repr = {}
    for b, members in enumerate(normal_bins):
        if members:
            s = Vector((0, 0, 0))
            for k in members:
                s += normals[face_indices[k]]
            bin_repr[b] = s.normalized() if s.length > 1e-12 else Vector((0, 0, 1))

    pairs = []
    used = set()
    for k in range(n):
        if k in used:
            continue
        fi = face_indices[k]
        nk = normals[fi]
        chosen = None

        # 1) KD nearest, small k, filtered by divergence
        for _co, j, dist in kd.find_n(centers[fi], min(16, n)):
            if j == k or j in used:
                continue
            if max_pair_distance is not None and dist > max_pair_distance:
                continue
            if nk.dot(normals[face_indices[j]]) < cos_thresh:
                chosen = (j, dist)
                break

        # 2) Fallback: scan only bins whose representative normal diverges
        if chosen is None:
            best_dist = float("inf")
            best_j = -1
            for b, repr_n in bin_repr.items():
                if nk.dot(repr_n) >= cos_thresh:
                    continue  # bin can't contain a divergent face
                for j in normal_bins[b]:
                    if j == k or j in used:
                        continue
                    fj = face_indices[j]
                    if nk.dot(normals[fj]) >= cos_thresh:
                        continue
                    d = (centers[fj] - centers[fi]).length
                    if max_pair_distance is not None and d > max_pair_distance:
                        continue
                    if d < best_dist:
                        best_dist = d
                        best_j = j
            if best_j >= 0:
                chosen = (best_j, best_dist)

        if chosen is not None:
            j, _ = chosen
            pairs.append((k, j))
            used.add(k)
            used.add(j)
    return pairs


def _project_to_surface(point, bvh):
    if bvh is None:
        return point
    loc, _n, _idx, _dist = bvh.find_nearest(point)
    return loc if loc is not None else point


def _build_deform_inverse_for_subset(obj, depsgraph, needed_indices):
    """
    Build inverse deformation matrices ONLY for `needed_indices`.
    Uses C-backed Matrix ops (acc + inv * w) instead of element loops.
    """
    arm_mods = [m for m in obj.modifiers if m.type == "ARMATURE"]
    arm_objs = [
        m.object for m in arm_mods if m.object is not None and m.use_vertex_groups
    ]
    if not arm_objs:
        return {i: Matrix.Identity(4) for i in needed_indices}, False

    # vertex group index -> bone inverse matrix (built once per armature)
    group_name = {vg.index: vg.name for vg in obj.vertex_groups}
    group_index_to_inv = {}
    for arm in arm_objs:
        arm_eval = arm.evaluated_get(depsgraph)
        arm_world = arm.matrix_world
        arm_world_inv = arm_world.inverted()
        for pb in arm.pose.bones:
            rest_local = arm.data.bones[pb.name].matrix_local
            pose_local = arm_world_inv @ (
                arm_world @ arm_eval.pose.bones[pb.name].matrix
            )
            inv = (pose_local @ rest_local.inverted()).inverted()
            # map any vertex group with this bone's name
            for gi, gname in group_name.items():
                if gname == pb.name:
                    group_index_to_inv[gi] = inv
                    break

    verts = obj.data.vertices
    out = {}
    any_deform = False
    for i in needed_indices:
        v = verts[i]
        acc = None
        total_w = 0.0
        for g in v.groups:
            inv = group_index_to_inv.get(g.group)
            if inv is None or g.weight <= 0.0:
                continue
            w = g.weight
            acc = inv * w if acc is None else acc + inv * w
            total_w += w
        if acc is not None and total_w > 0.0:
            out[i] = acc * (1.0 / total_w)
            any_deform = True
        else:
            out[i] = Matrix.Identity(4)
    return out, any_deform


def get_vertexgroup_weights(obj, vertex_group_name):
    me = obj.data
    n_verts = len(me.vertices)

    vg = obj.vertex_groups.get(vertex_group_name)
    if vg is None:
        raise ValueError(f"Vertex group '{vertex_group_name}' not found")
    vg_index = vg.index

    # ---- weights ----
    vertexgroup_weights = [0.0] * n_verts
    for v in me.vertices:
        for g in v.groups:
            if g.group == vg_index:
                vertexgroup_weights[v.index] = g.weight
                break

    return vertexgroup_weights


# =============================================================================
# Main function — optimized
# =============================================================================
def create_new_shapekey(obj):
    n_verts = len(obj.data.vertices)
    key_blocks = obj.data.shape_keys.key_blocks
    ref_key = obj.data.shape_keys.reference_key

    base_name = f"CloseFaces_f{bpy.context.scene.frame_current}"
    existing = key_blocks.get(base_name)
    if existing is not None:
        obj.shape_key_remove(existing)
    target_key = obj.shape_key_add(name=base_name, from_mix=False)
    target_key.relative_key = ref_key
    target_key.value = 1.0
    for i in range(n_verts):
        target_key.data[i].co = ref_key.data[i].co.copy()


def close_facing_away_faces_posed_optimized(
    obj,
    vertex_group_name,
    shape_key_name=None,
    new_key_name=None,
    divergence_deg=75.0,
    steps=10,
    stopping_point=1,
    strength=0.5,
    preserve_threshold=0.75,
    preserve_min_threshold=0.2,
    max_pair_distance=None,
    use_proximity=True,
    frame=None,
    preserve_volume=True,
    preview_only=False,
):

    timer = Timer()
    if obj.type != "MESH":
        raise TypeError("obj must be a MESH object")

    me = obj.data
    n_verts = len(obj.data.vertices)

    # ---- single to_mesh() for posed coords + topology ----
    depsgraph = bpy.context.evaluated_depsgraph_get()
    timer.elapsed("close_facing_away_faces_posed_optimized - Desgraph")
    posed_mesh, evaluated_mesh, face_polys, _eval_edges = _read_evaluated_data(
        obj, depsgraph, n_verts
    )
    orig_posed = [c.copy() for c in posed_mesh]

    # ---- topology from ORIGINAL mesh (no bmesh) ----
    face_verts = [tuple(p.vertices) for p in me.polygons]
    # ---- proximity BVH only when needed (Optimization 5) ----
    posed_bvh = (
        _build_bvh_from_face_data(posed_mesh, face_verts) if use_proximity else None
    )

    timer.elapsed("close_facing_away_faces_posed_optimized - _read_evaluated_data")

    # ---- shape keys / target key ----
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
            create_new_shapekey(obj)
            created_new = True

    timer.elapsed("close_facing_away_faces_posed_optimized - get active shape key")

    vertexgroup_weights = get_vertexgroup_weights(obj, vertex_group_name)

    timer.elapsed("close_facing_away_faces_posed_optimized - get_vertexgroup_weights")

    region_verts = [i for i in range(n_verts) if vertexgroup_weights[i] > 0.85]
    preserve_volume_verts = [
        i
        for i in range(n_verts)
        if preserve_min_threshold < vertexgroup_weights[i] < preserve_threshold
    ]

    masked_shape_keys = [
        i
        for i in range(n_verts)
        if preserve_min_threshold < vertexgroup_weights[i] < 0.7
    ]
    smooth_vertices = [
        i
        for i in range(n_verts)
        if vertexgroup_weights[i] >=.65
    ]

    # intersection_verts = find_weighted_vertices_inside_reference(
    #     obj,
    #     obj,
    #     ev_mesh=posed_mesh,
    #     depsgraph=depsgraph,
    #     face_polys=face_polys,
    #     vertexgroup_weights=vertexgroup_weights,
    #     weight_threshold=.5,
    # )
    intersection_verts = get_connected_inside_vertices(
        depsgraph, obj, region_verts
    )
    intersection_region_set = set(intersection_verts)
    preserve_volume_set = set(
        preserve_volume_verts
    )  # -intersection_region_set  # hoisted (Optimization 8)

    timer.elapsed(
        "close_facing_away_faces_posed_optimized - find_weighted_vertices_inside_reference"
    )

    preview_selected_regions(obj, smooth_vertices, hex_color="#ff8800")
    preview_selected_regions(obj, preserve_volume_verts, hex_color="#88ff88")
    preview_selected_regions(obj, intersection_verts, hex_color="#ff0000")
    timer.elapsed("close_facing_away_faces_posed_optimized - preview_selected_regions")

    if preview_only:
        if obj.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        return

    if len(intersection_verts) < 3:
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

    intersection_region_face_indices = [
        fi
        for fi, fv in enumerate(face_verts)
        if all(vi in intersection_region_set for vi in fv)
    ]
    preserve_face_indices = [
        fi
        for fi, fv in enumerate(face_verts)
        if all(vi in preserve_volume_set for vi in fv)
    ]

    if len(intersection_region_face_indices) < 2:
        return {
            "region_faces": len(intersection_region_face_indices),
            "pairs": 0,
            "moved_vertices": 0,
            "volume_lost": 0.0,
            "push_distance": 0.0,
            "has_deformation": False,
            "target": target_key.name,
            "created_new": created_new,
        }

    # face_verts from evaluated mesh should match original topology
    # (same vertex indices); use the original face_verts for consistency
    # with the rest-mesh indexing.
    # (eval_face_verts is identical in ordering for topology-preserving modifiers.)

    # ---- face data: single pass, cached ----
    centers_orig, normals_orig, areas_orig = _compute_all_face_data(
        face_verts, orig_posed
    )
    centers_now, normals_now, areas_now = _compute_all_face_data(face_verts, posed_mesh)

    # ---- divergent pairs ----
    pairs = _find_divergent_face_pairs(
        intersection_region_face_indices,
        centers_now,
        normals_now,
        divergence_deg=divergence_deg,
        max_pair_distance=max_pair_distance,
    )
    if not pairs:
        return {
            "region_faces": len(intersection_region_face_indices),
            "pairs": 0,
            "moved_vertices": 0,
            "volume_lost": 0.0,
            "push_distance": 0.0,
            "has_deformation": False,
            "target": target_key.name,
            "created_new": created_new,
        }

    # ---- accumulate targets ----
    accum = {}
    counts = {}
    for ka, kb in pairs:
        fa = intersection_region_face_indices[ka]
        fb = intersection_region_face_indices[kb]
        mid = (centers_now[fa] + centers_now[fb]) * 0.5
        target = _project_to_surface(mid, posed_bvh)
        for fi in (fa, fb):
            for vi in face_verts[fi]:
                if vi in accum:
                    accum[vi] += target
                    counts[vi] += 1
                else:
                    accum[vi] = target.copy()
                    counts[vi] = 1

    # ---- move region vertices toward targets ----

    moved = set()
    n_steps = max(1, int(steps))
    stop = n_steps * stopping_point

    for s in range(1, n_steps + 1):
        if not s < stop:
            break

        fraction = min(1.0, strength * s / n_steps)
        for vi, total in accum.items():
            if vi in masked_shape_keys:
                continue

            target = total / counts[vi]
            posed_mesh[vi] = posed_mesh[vi].lerp(target, fraction)
            moved.add(vi)

    # ---- volume preservation ----
    volume_lost = 0.0
    push_distance = 0.0
    if preserve_volume and preserve_volume_verts and intersection_region_face_indices:
        # Recompute face data after the move — needed for volume & normals.
        # Single pass; if no vertices moved, we can reuse the pre-move cache.
        if moved:
            centers_now, normals_now, areas_now = _compute_all_face_data(
                face_verts, posed_mesh
            )

        volume_lost, _ = _calculate_volume_loss_region(
            centers_orig,
            normals_orig,
            areas_orig,
            centers_now,
            normals_now,
            areas_now,
            intersection_region_face_indices,
        )

        intersection_area = sum(
            areas_now[fi] for fi in intersection_region_face_indices
        )
        preserve_area = sum(areas_now[fi] for fi in preserve_face_indices)

        n_band = len(preserve_volume_verts)
        n_reg = len(intersection_verts)
        if preserve_area > 1e-9:
            push_distance = volume_lost / preserve_area
        elif intersection_area > 1e-9:
            push_distance = volume_lost * (n_reg / max(1, n_band)) / intersection_area

        if abs(push_distance) > 1e-12:
            vn_now = _vertex_normals_from_face_normals(face_verts, normals_now, n_verts)
            for i in preserve_volume_verts:
                n = vn_now[i]
                if n.length_squared > 1e-12:
                    posed_mesh[i] = posed_mesh[i] + n * push_distance
                    moved.add(i)

    # ---- map posed delta -> rest space (only for moved vertices) ----
    deform_inv, has_deform = _build_deform_inverse_for_subset(obj, depsgraph, moved)

    # ---- write with foreach_set (single RNA call) ----
    if moved:
        flat = [0.0] * (n_verts * 3)
        key_data = target_key.data
        # Read current coordinates once
        key_data.foreach_get("co", flat)
        for i in moved:
            dp = posed_mesh[i] - orig_posed[i]
            if dp.length_squared == 0.0:
                continue
            dr = deform_inv[i].to_3x3() @ dp
            base = i * 3
            flat[base] += dr.x
            flat[base + 1] += dr.y
            flat[base + 2] += dr.z
        key_data.foreach_set("co", flat)

    if target_key.value == 0:
        target_key.value = 1

    obj.data.update()
    obj.data.shape_keys.update_tag()

    return {
        "region_faces": len(intersection_region_face_indices),
        "pairs": len(pairs),
        "moved_vertices": len(moved),
        "volume_lost": volume_lost,
        "push_distance": push_distance,
        "has_deformation": has_deform,
        "target": target_key.name,
        "created_new": created_new,
    }


def extract_evaluated_mesh(obj, depsgraph, expected_verts=None):
    """
    Extract the evaluated (deformed) mesh of `obj`.
    Returns (verts_world, polygons, bbox_min, bbox_max) — all in WORLD space.
    `polygons` is a list of vertex-index tuples.
    """
    ev = obj.evaluated_get(depsgraph)
    me = ev.to_mesh()
    try:
        if expected_verts is not None and len(me.vertices) != expected_verts:
            raise RuntimeError(
                f"Evaluated vertex count {len(me.vertices)} differs "
                f"from original {expected_verts}; a modifier changes topology."
            )
        world = obj.matrix_world.copy()
        verts_world = [world @ v.co for v in me.vertices]
        polygons = [tuple(p.vertices) for p in me.polygons]
    finally:
        ev.to_mesh_clear()

    if verts_world:
        min_xyz = Vector(
            (
                min(v.x for v in verts_world),
                min(v.y for v in verts_world),
                min(v.z for v in verts_world),
            )
        )
        max_xyz = Vector(
            (
                max(v.x for v in verts_world),
                max(v.y for v in verts_world),
                max(v.z for v in verts_world),
            )
        )
    else:
        min_xyz = max_xyz = Vector((0, 0, 0))
    return verts_world, polygons, min_xyz, max_xyz


def get_painted_vertices(obj, weight_threshold, vertexgroup_weights: list):
    out = []
    for index, weight in enumerate(vertexgroup_weights):
        if weight > weight_threshold:
            out.append(index)

    return out


def build_reference_bvh(verts_world, polygons):
    """Build a BVH from world-space reference verts + polygon tuples."""
    bm = bmesh.new()
    for co in verts_world:
        bm.verts.new(co)
    bm.verts.ensure_lookup_table()
    for fv in polygons:
        try:
            bm.faces.new([bm.verts[i] for i in fv])
        except ValueError:
            pass
    bm.faces.ensure_lookup_table()
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def find_weighted_vertices_inside_reference(
    obj,
    reference_object,
    ev_mesh=None,
    depsgraph=None,
    face_polys=None,
    vertexgroup_weights=None,
    weight_threshold=0.7,
    frame=None,
    epsilon=0.005,
):
    """
    Return indices of `obj`'s vertices that are painted above
    `weight_threshold` and inside `reference_object`.

    Parameters
    ----------
    obj : bpy.types.Object
        Mesh whose vertices are tested.
    reference_object : bpy.types.Object
        Mesh whose interior defines "inside". May be `obj` itself.
    vertex_group_name : str
    ev_mesh : tuple or None
        (verts_world, polygons, bbox_min, bbox_max) for `obj`, from
        `extract_evaluated_mesh`. Computed on demand if None.
    ref_mesh : tuple or None
        Same format for `reference_object`. If `reference_object is obj`
        and `ref_mesh is None`, `ev_mesh` is reused.
    painted : list[int] or None
        Pre-computed painted vertex indices. Computed on demand if None.
    weight_threshold : float
        Used only when `painted is None`.
    frame : int or None
        Frame to sample the pose at. Ignored if both meshes are pre-extracted.
    epsilon : float
        Ray-origin offset for surface vertices.

    Returns
    -------
    list[int]
        Vertex indices of `obj` inside the reference and painted.
    """
    # ---- resolve inputs ----
    if frame is not None and (ev_mesh is None):
        bpy.context.scene.frame_set(frame)

    if ev_mesh is None:
        ev_mesh, _, __, __ = extract_evaluated_mesh(obj, depsgraph)

    ref_mesh, face_polys, ref_min, ref_max = extract_evaluated_mesh(
        reference_object, depsgraph
    )

    selected_vertices = get_painted_vertices(obj, weight_threshold, vertexgroup_weights)

    if not selected_vertices:
        return []

    verts_world = ev_mesh
    ref_verts = ref_mesh

    # ---- build reference BVH once ----
    ref_bvh = build_reference_bvh(ref_verts, face_polys)

    # ---- bounding box pre-filter ----
    candidates = []
    for i in selected_vertices:
        p = verts_world[i]
        if (
            ref_min.x <= p.x <= ref_max.x
            and ref_min.y <= p.y <= ref_max.y
            and ref_min.z <= p.z <= ref_max.z
        ):
            candidates.append(i)
    if not candidates:
        return []

    # ---- inside test: ray cast parity ----
    # Two oblique directions to avoid edge-graze miscounts.

    result = []
    # Precompute once per reference
    diag = (ref_max - ref_min).length
    max_ray_length = diag + max(0.5, diag * 0.01)

    dirs = (
        Vector((0.577, 0.577, 0.577)).normalized(),
        Vector((0.3, 0.7, 0.65)).normalized(),
    )

    for i in candidates:
        p = verts_world[i]
        inside = False
        for d in dirs:
            origin = p + d * epsilon
            hits = 0
            current_origin = origin
            while True:
                hit, _n, _idx, _dist = ref_bvh.ray_cast(
                    current_origin, d, max_ray_length
                )
                if hit is None:
                    break
                hits += 1
                current_origin = hit + d * epsilon
                if hits > 1000:
                    break
            if hits % 2 == 1:
                inside = True
                break
        if inside:
            result.append(i)
    return result


import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from collections import deque


def get_connected_inside_vertices(depsgraph, obj, seed_indices):
    """
    Returns a set of vertex indices that are inside `obj`, expanding outward
    along connected edges starting from `seed_indices`.
    """
    if obj.type != "MESH":
        raise ValueError("Object must be a MESH.")

    # Create evaluated mesh and BMesh to account for modifiers and read topology
    # depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    mesh = eval_obj.to_mesh()

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    # Build BVHTree in local space for fast raycasting
    bvh = BVHTree.FromBMesh(bm)

    # Epsilon offset to prevent self-intersection with the vertex's own faces
    eps = 1e-4
    ray_dir = Vector((0.0, 0.0, 1.0))
    world_matrix = eval_obj.matrix_world

    def is_point_inside(pt):
        """
        Determines if a point is inside the mesh using parity raycasting
        (odd number of face hits = inside).
        """
        ray_dir = get_normal_from_bvh(bvh, pt, bm)

        hits = 0
        origin = pt + ray_dir * eps

        while True:
            location, normal, index, distance = bvh.ray_cast(origin, ray_dir)
            if location is None:
                break
            hits += 1
            # Advance origin slightly past the hit face to continue casting
            origin = location + ray_dir * eps

        return (hits % 2) == 1 and hits > 0

    inside_indices = set()
    visited = set()
    queue = deque()

    # Initialize queue with valid seed indices
    max_idx = len(bm.verts) - 1
    for idx in seed_indices:
        if 0 <= idx <= max_idx and idx not in visited:
            visited.add(idx)
            # Verify the seed is actually inside before expanding from it
            if is_point_inside(bm.verts[idx].co):
                inside_indices.add(idx)
                queue.append(idx)

    # # Flood-fill along connected edges
    # while queue:
    #     curr_idx = queue.popleft()
    #     curr_vert = bm.verts[curr_idx]

    #     for edge in curr_vert.link_edges:
    #         other_vert = edge.other_vert(curr_vert)
    #         other_idx = other_vert.index

    #         if other_idx not in visited:
    #             visited.add(other_idx)
    #             if is_point_inside(other_vert.co):
    #                 inside_indices.add(other_idx)
    #                 queue.append(other_idx)

    # Clean up memory
    bm.free()
    eval_obj.to_mesh_clear()

    return sorted(inside_indices)


from mathutils import Vector


def get_normal_from_bvh(bvh, point, bm=None, matrix_world=None, max_dist=None):
    """
    Returns the surface normal at the closest point on `bvh` to `point`.

    Args:
        bvh: Pre-built mathutils.bvhtree.BVHTree (assumed to be in object local space
             unless matrix_world is None).
        point: Sequence or Vector representing the query point (in WORLD space if
               matrix_world is provided, otherwise in the BVH's own space).
        bm: Optional BMesh matching `bvh`. If provided, interpolates vertex normals
            across the hit face; if None, returns the flat polygon normal from the BVH.
        matrix_world: Optional 4x4 Matrix of the object. When given, transforms `point`
                      into local space for lookup and transforms the resulting normal
                      back to world space.
        max_dist: Optional float max search distance (in the same space as `point`).

    Returns:
        mathutils.Vector (normalized) or None if no hit is found within `max_dist`.
    """
    pt = Vector(point)

    if matrix_world is not None:
        pt_query = matrix_world.inverted() @ pt
    else:
        pt_query = pt

    location, normal, face_idx, dist = bvh.find_nearest(pt_query)
    if location is None:
        return None

    if max_dist is not None:
        if matrix_world is not None:
            actual_dist = (matrix_world.to_3x3() @ (location - pt_query)).length
        else:
            actual_dist = dist
        if actual_dist > max_dist:
            return None

    if bm is not None and face_idx is not None:
        face = bm.faces[face_idx]
        blend = Vector((0.0, 0.0, 0.0))
        total_w = 0.0
        for loop in face.loops:
            d = (location - loop.vert.co).length
            w = 1.0 / max(d, 1e-8)
            blend += loop.vert.normal * w
            total_w += w
        if total_w > 0.0 and blend.length > 1e-8:
            normal = blend / total_w

    if matrix_world is not None:
        normal_matrix = matrix_world.to_3x3().inverted().transposed()
        normal = normal_matrix @ normal

    return normal.normalized()
