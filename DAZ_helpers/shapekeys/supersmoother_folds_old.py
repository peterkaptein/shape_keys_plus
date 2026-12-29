import bpy
import bmesh
import math
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree


def smooth_overlapping_meshes_posed(
    obj,
    vertex_group_name,
    shape_key_name=None,
    divergence_deg=65.0,
    steps=10,
    percentage=0.5,
    strength=0.5,
    weight_threshold=0.5,
    max_pair_distance=None,
    use_proximity=True,
    frame=None,
):

    stop_at = steps * percentage
    if obj.type != "MESH":
        raise TypeError("obj must be a MESH object")
    if not obj.data.shape_keys:
        # No shape keys at all: create one and use it as the target
        obj.shape_key_add(name="Basis", from_mix=False)

    vg = obj.vertex_groups.get(vertex_group_name)
    if vg is None:
        raise ValueError(f"Vertex group '{vertex_group_name}' not found")
    vg_index = vg.index

    key_blocks = obj.data.shape_keys.key_blocks
    ref_key = obj.data.shape_keys.reference_key

    # ---- determine target shape key ----
    if shape_key_name is not None:
        target_key = key_blocks.get(shape_key_name)
        if target_key is None:
            raise ValueError(f"Shape key '{shape_key_name}' not found")
        if target_key == ref_key:
            raise ValueError("Cannot modify the Basis shape key")
        created_new = False
    else:
        active_idx = obj.active_shape_key_index
        if active_idx < 0 or active_idx >= len(key_blocks):
            raise ValueError("No active shape key selected")
        target_key = key_blocks[active_idx]
        created_new = False

    n_verts = len(obj.data.vertices)

    # ---- weights ----
    vertex_weights = [0.0] * n_verts
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group == vg_index:
                vertex_weights[v.index] = g.weight
                break

    weighted = [i for i in range(n_verts) if vertex_weights[i] > weight_threshold]
    if not weighted:
        return {
            "region_faces": 0,
            "pairs": 0,
            "moved_vertices": 0,
            "has_deformation": False,
            "target": target_key.name,
        }
    weighted_set = set(weighted)

    # ---- frame ----
    if frame is not None:
        bpy.context.scene.frame_set(frame)

    # ---- topology from rest mesh ----
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    adjacency = [None] * n_verts
    for v in bm.verts:
        adjacency[v.index] = [e.other_vert(v).index for e in v.link_edges]
    region_face_indices = []
    for f in bm.faces:
        if all(v.index in weighted_set for v in f.verts):
            region_face_indices.append(f.index)
    face_verts = {
        fi: tuple(v.index for v in bm.faces[fi].verts) for fi in region_face_indices
    }
    bm.free()

    if len(region_face_indices) < 2:
        return {
            "region_faces": len(region_face_indices),
            "pairs": 0,
            "moved_vertices": 0,
            "has_deformation": False,
            "target": target_key.name,
        }

    # ---- read POSED coordinates ----
    depsgraph = bpy.context.evaluated_depsgraph_get()
    obj_eval = obj.evaluated_get(depsgraph)
    ev_mesh = obj_eval.to_mesh()
    try:
        if len(ev_mesh.vertices) != n_verts:
            raise RuntimeError(
                f"Evaluated vertex count {len(ev_mesh.vertices)} differs "
                f"from original {n_verts}; a modifier changes topology."
            )
        posed_vertexes = [v.co.copy() for v in ev_mesh.vertices]
    finally:
        obj_eval.to_mesh_clear()

    orig_posed = [c.copy() for c in posed_vertexes]

    # ---- face centers and normals in POSED space ----
    centers = []
    normals = []
    for face_index in region_face_indices:
        vertex_index = face_verts[face_index]
        pts = [posed_vertexes[i] for i in vertex_index]
        c = sum(pts, Vector((0, 0, 0))) / len(pts)
        centers.append(c)
        if len(pts) >= 3:
            e1 = pts[1] - pts[0]
            e2 = pts[2] - pts[0]
            n = e1.cross(e2)
            n = n.normalized() if n.length > 1e-12 else Vector((0, 0, 1))
        else:
            n = Vector((0, 0, 1))
        normals.append(n)

    n_faces = len(region_face_indices)

    # ---- KD-tree over face centers ----
    kd = KDTree(n_faces)
    for i, c in enumerate(centers):
        kd.insert(c, i)
    kd.balance()

    cos_thresh = math.cos(math.radians(divergence_deg))

    # ---- pair divergent faces ----
    pairs = []
    used = set()
    for i in range(n_faces):
        if i in used:
            continue
        chosen = None
        for co, j, dist in kd.find_n(centers[i], min(8, n_faces)):
            if j == i:
                continue
            if max_pair_distance is not None and dist > max_pair_distance:
                continue
            if normals[i].dot(normals[j]) < cos_thresh:
                chosen = (j, dist)
                break
        if chosen is None:
            best_dist, best_j = float("inf"), -1
            for j in range(n_faces):
                if j == i:
                    continue
                d = (centers[j] - centers[i]).length
                if max_pair_distance is not None and d > max_pair_distance:
                    continue
                if normals[i].dot(normals[j]) < cos_thresh and d < best_dist:
                    best_dist, best_j = d, j
            if best_j >= 0:
                chosen = (best_j, best_dist)
        if chosen is not None:
            j, _ = chosen
            if j not in used:
                pairs.append((i, j))
                used.add(i)
                used.add(j)

    if not pairs:
        return {
            "region_faces": n_faces,
            "pairs": 0,
            "moved_vertices": 0,
            "has_deformation": False,
            "target": target_key.name,
        }

    # ---- BVH of POSED surface (for proximity) ----
    posed_bvh = None
    if use_proximity:
        pb = bmesh.new()
        for co in posed_vertexes:
            pb.verts.new(co)
        pb.verts.ensure_lookup_table()
        for face_index, vertex_index in face_verts.items():
            try:
                pb.faces.new([pb.verts[i] for i in vertex_index])
            except ValueError:
                pass
        pb.faces.ensure_lookup_table()
        posed_bvh = BVHTree.FromBMesh(pb)
        pb.free()

    # ---- accumulate targets per vertex ----
    accum = {}
    counts = {}
    for a_idx, b_idx in pairs:
        mid = (centers[a_idx] + centers[b_idx]) * 0.5
        target = mid
        if use_proximity and posed_bvh is not None:
            loc, _n, _idx, _dist = posed_bvh.find_nearest(mid)

            if loc is not None:
                target = loc
        for face_index in (region_face_indices[a_idx], region_face_indices[b_idx]):
            for vertex_index in face_verts[face_index]:
                accum.setdefault(vertex_index, Vector((0, 0, 0)))
                accum[vertex_index] += target
                counts[vertex_index] = counts.get(vertex_index, 0) + 1

    # ---- move posed vertices toward targets ----
    n_steps = max(1, int(steps))
    for s in range(1, n_steps + 1):
        fraction = min(1.0, strength * s / n_steps)
        for vertex_index, total in accum.items():
            posed_vertexes[vertex_index] = posed_vertexes[vertex_index].lerp(total / counts[vertex_index], fraction)
        if not s < stop_at:
            # Stop
            break

    # ---- map posed delta back to rest space ----
    deform_inv, has_deform = _build_deform_inverse_posed(obj, depsgraph, n_verts)

    # ---- write delta to target key ----
    for i in range(n_verts):
        delta_posed = posed_vertexes[i] - orig_posed[i]
        if delta_posed.length_squared == 0.0:
            continue
        linear_inv = deform_inv[i].to_3x3()
        delta_rest = linear_inv @ delta_posed
        target_key.data[i].co = target_key.data[i].co + delta_rest

    obj.data.update()
    obj.data.shape_keys.update_tag()

    return {
        "region_faces": n_faces,
        "pairs": len(pairs),
        "moved_vertices": len(accum),
        "has_deformation": has_deform,
        "target": target_key.name,
        "created_new": created_new,
    }


def _build_deform_inverse_posed(obj, depsgraph, n_verts):
    """
    Per-vertex inverse deformation matrix (4x4) mapping posed-space
    displacements to rest-space displacements (LBS approximation).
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



def smooth_closed_region(
    obj,
    vertex_group_name,
    shape_key_name=None,
    smoothing_factor=0.5,
    iterations=5,
    weight_threshold=0.8,
    frame=None,
):

    if obj.type != 'MESH':
        raise TypeError("obj must be a MESH object")

    vg = obj.vertex_groups.get(vertex_group_name)
    if vg is None:
        raise ValueError(f"Vertex group '{vertex_group_name}' not found")
    vg_index = vg.index

    n_verts = len(obj.data.vertices)

    # ---- ensure shape keys exist ----
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis", from_mix=False)

    key_blocks = obj.data.shape_keys.key_blocks
    ref_key = obj.data.shape_keys.reference_key

    # ---- choose target key ----
    if shape_key_name is not None:
        target_key = key_blocks.get(shape_key_name)
        if target_key is None:
            raise ValueError(f"Shape key '{shape_key_name}' not found")
        if target_key == ref_key:
            raise ValueError("Cannot modify the Basis shape key")
        created_new = False
    else:
        active_idx = obj.active_shape_key_index
        if active_idx < 0 or active_idx >= len(key_blocks):
            raise ValueError("No active shape key selected")
        target_key = key_blocks[active_idx]
        created_new = False

    # ---- weights ----
    weight = [0.0] * n_verts
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group == vg_index:
                weight[v.index] = g.weight
                break

    region = [i for i in range(n_verts) if weight[i] > weight_threshold]
    if not region:
        return {"region_vertices": 0, "iterations": iterations,
                "moved_vertices": 0, "has_deformation": False,
                "target": target_key.name, "created_new": created_new}
    region_set = set(region)

    # ---- frame ----
    if frame is not None:
        bpy.context.scene.frame_set(frame)

    # ---- topology (rest mesh) ----
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    adjacency = [None] * n_verts
    for v in bm.verts:
        adjacency[v.index] = [e.other_vert(v).index for e in v.link_edges]
    bm.free()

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

    # ---- Laplacian smoothing in POSED space ----
    # Only region vertices move; their neighbors (inside or outside) are
    # used as references so the region blends into the surrounding mesh.
    moved = set()
    for _ in range(max(0, int(iterations))):
        new_pos = {}
        for i in region:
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

    if not moved:
        return {"region_vertices": len(region), "iterations": iterations,
                "moved_vertices": 0, "has_deformation": False,
                "target": target_key.name, "created_new": created_new}

    # ---- map posed delta back to rest space ----
    deform_inv, has_deform = _build_deform_inverse_posed(obj, depsgraph, n_verts)

    for i in moved:
        delta_posed = posed[i] - orig_posed[i]
        if delta_posed.length_squared == 0.0:
            continue
        linear_inv = deform_inv[i].to_3x3()
        delta_rest = linear_inv @ delta_posed
        target_key.data[i].co = target_key.data[i].co + delta_rest

    obj.data.update()
    obj.data.shape_keys.update_tag()

    return {
        "region_vertices": len(region),
        "iterations": iterations,
        "moved_vertices": len(moved),
        "has_deformation": has_deform,
        "target": target_key.name,
        "created_new": created_new,
    }