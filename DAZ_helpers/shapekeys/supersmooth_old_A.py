import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


def smooth_weighted_region_shapekey_shortest(
    obj,
    shape_key_name,
    vertex_group_name,
    weight_threshold=0.5,
    max_iterations=300,
    tolerance=1e-5,
    boundary_weight=0.0,
    anti_overlap=True,
    overlap_distance=1e-4,
    final_intersection_check=True,
    project_to_surface=False,
):

    # ---- Validate ----
    if obj.type != 'MESH':
        raise TypeError("obj must be a MESH object")
    if not obj.data.shape_keys:
        raise ValueError("Object has no shape keys")

    key_blocks = obj.data.shape_keys.key_blocks
    key = key_blocks.get(shape_key_name)
    if key is None:
        raise ValueError(f"Shape key '{shape_key_name}' not found")
    if key == obj.data.shape_keys.reference_key:
        raise ValueError("Cannot smooth the Basis shape key; edit the mesh "
                         "directly instead")

    vg = obj.vertex_groups.get(vertex_group_name)
    if vg is None:
        raise ValueError(f"Vertex group '{vertex_group_name}' not found")
    vg_index = vg.index

    # ---- Read weights once ----
    n_verts = len(obj.data.vertices)
    weight = [0.0] * n_verts
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group == vg_index:
                weight[v.index] = g.weight
                break

    # ---- Build topology from mesh (shared across shape keys) ----
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Adjacency as plain lists of ints (fast iteration)
    adjacency = [None] * n_verts
    for v in bm.verts:
        adjacency[v.index] = [e.other_vert(v).index for e in v.link_edges]

    # Faces as tuples of vertex indices (for BVH + final check)
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]

    # ---- Shape-key coordinates into a Python list (single RNA read) ----
    coords = [key.data[i].co.copy() for i in range(n_verts)]
    orig_coords = [c.copy() for c in coords]  # for rollback / projection

    # ---- Classify boundary vs interior ----
    in_region = [w > weight_threshold for w in weight]

    boundary = []
    interior = []
    for i in range(n_verts):
        if not in_region[i]:
            continue
        is_b = False
        for e in bm.verts[i].link_edges:
            other = e.other_vert(bm.verts[i]).index
            if not in_region[other]:
                is_b = True
                break
            if len(e.link_faces) < 2:  # open mesh edge
                is_b = True
                break
        (boundary if is_b else interior).append(i)

    if not interior:
        bm.free()
        return {"boundary": boundary, "interior": interior,
                "iterations": 0, "converged": True,
                "rejected": 0, "rolled_back": False}

    # ---- Optional BVH of the original shape-key surface ----
    if project_to_surface:
        orig_bm = bmesh.new()
        orig_bm.from_mesh(obj.data)
        orig_bm.verts.ensure_lookup_table()
        for i, v in enumerate(orig_bm.verts):
            v.co = orig_coords[i]
        bvh_orig = BVHTree.FromBMesh(orig_bm)
        orig_bm.free()
    else:
        bvh_orig = None

    # ---- KD-tree for per-move overlap check ----
    if anti_overlap:
        def build_kd():
            kd = KDTree(n_verts)
            for i, c in enumerate(coords):
                kd.insert(c, i)
            kd.balance()
            return kd
        kd = build_kd()
    else:
        build_kd = None
        kd = None

    # Precompute "allowed to be close" sets (1-ring + 2-ring) lazily
    _allowed_cache = {}

    def allowed_set(i):
        s = _allowed_cache.get(i)
        if s is not None:
            return s
        s = set(adjacency[i])
        for n in adjacency[i]:
            s.update(adjacency[n])
        s.add(i)
        _allowed_cache[i] = s
        return s

    def vertex_overlaps(i, pos):
        for _co, other, _dist in kd.find_range(pos, overlap_distance):
            if other not in allowed_set(i):
                return True
        return False

    # ---- Harmonic solve (Jacobi iteration, boundary pinned) ----
    rejected = 0
    converged = False
    iterations_done = 0

    # We smooth only interior vertices; boundary moves only if boundary_weight > 0
    smooth_set = interior if boundary_weight == 0.0 else interior + boundary

    for it in range(max_iterations):
        iterations_done = it + 1
        max_move = 0.0
        new_coords = {}

        for i in smooth_set:
            nbrs = adjacency[i]
            if not nbrs:
                continue
            acc = Vector((0.0, 0.0, 0.0))
            for n in nbrs:
                acc += coords[n]
            avg = acc / len(nbrs)
            if i in boundary:  # boundary_weight > 0 case
                target = coords[i].lerp(avg, boundary_weight)
            else:
                target = avg

            if project_to_surface and bvh_orig is not None:
                loc, _n, _idx, _dist = bvh_orig.find_nearest(target)
                if loc is not None:
                    target = loc

            new_coords[i] = target

        # Apply with overlap validation
        for i, target in new_coords.items():
            old = coords[i]
            move = (target - old).length
            if move > max_move:
                max_move = move

            if anti_overlap:
                # Temporarily place, test, revert if needed
                coords[i] = target
                if vertex_overlaps(i, target):
                    coords[i] = old
                    rejected += 1
                    continue
            else:
                coords[i] = target

        # Refresh KD-tree once per iteration (cheaper than per-vertex)
        if anti_overlap:
            kd = build_kd()

        if max_move < tolerance:
            converged = True
            break

    # ---- Final self-intersection check with BVH ----
    rolled_back = False
    if final_intersection_check:
        # Build a temporary bmesh with final coords and test face-face overlap
        test_bm = bmesh.new()
        test_bm.from_mesh(obj.data)
        test_bm.verts.ensure_lookup_table()
        for i, v in enumerate(test_bm.verts):
            v.co = coords[i]
        test_bm.faces.ensure_lookup_table()
        bvh = BVHTree.FromBMesh(test_bm)
        # bvh.overlap(bvh) returns pairs (a, b) of self-intersecting faces.
        # Filter out adjacent faces (they share a vertex/edge - not a real overlap).
        overlapping = bvh.overlap(bvh)
        real_overlaps = []
        for a_idx, b_idx in overlapping:
            if a_idx == b_idx:
                continue
            fa = set(faces[a_idx])
            fb = set(faces[b_idx])
            if fa & fb:
                continue  # adjacent faces share verts - not an overlap
            real_overlaps.append((a_idx, b_idx))
        test_bm.free()

        if real_overlaps:
            # Roll back the whole solve to be safe
            coords = orig_coords
            rolled_back = True

    # ---- Write back to the shape key (single RNA write pass) ----
    for i in range(n_verts):
        key.data[i].co = coords[i]

    bm.free()
    obj.data.update()

    return {
        "boundary": boundary,
        "interior": interior,
        "iterations": iterations_done,
        "converged": converged,
        "rejected": rejected,
        "rolled_back": rolled_back,
    }

def set_armature_edit_display(obj, enabled:bool):
    
    if obj.type != 'MESH':
        return 0

    count = 0
    for mod in obj.modifiers:
        if mod.type == 'ARMATURE':
            mod.show_in_editmode = bool(enabled)
            count += 1
    return count

import bpy


def get_selected_vertex_group_name(obj=None):

    if obj is None:
        obj = bpy.context.active_object
    if obj is None:
        return None

    vg = obj.vertex_groups.active
    return vg.name if vg is not None else None


import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree


def smooth_weighted_region_shapekey_posed(
    obj,
    shape_key_name,
    vertex_group_name,
    weight_threshold=0.5,
    max_iterations=300,
    tolerance=1e-5,
    boundary_weight=0.0,
    anti_overlap=True,
    overlap_distance=1e-4,
    final_intersection_check=True,
    project_to_surface=False,
):
   
    # ---------- validation ----------
    if obj.type != 'MESH':
        raise TypeError("obj must be a MESH object")
    if not obj.data.shape_keys:
        raise ValueError("Object has no shape keys")

    key_blocks = obj.data.shape_keys.key_blocks
    key = key_blocks.get(shape_key_name)
    if key is None:
        raise ValueError(f"Shape key '{shape_key_name}' not found")
    if key == obj.data.shape_keys.reference_key:
        raise ValueError("Cannot smooth the Basis shape key")

    vg = obj.vertex_groups.get(vertex_group_name)
    if vg is None:
        raise ValueError(f"Vertex group '{vertex_group_name}' not found")
    vg_index = vg.index

    n_verts = len(obj.data.vertices)

    # ---------- read weights once ----------
    weight = [0.0] * n_verts
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group == vg_index:
                weight[v.index] = g.weight
                break

    # ---------- topology from rest mesh ----------
    bm_rest = bmesh.new()
    bm_rest.from_mesh(obj.data)
    bm_rest.verts.ensure_lookup_table()
    bm_rest.edges.ensure_lookup_table()
    bm_rest.faces.ensure_lookup_table()

    adjacency = [None] * n_verts
    for v in bm_rest.verts:
        adjacency[v.index] = [e.other_vert(v).index for e in v.link_edges]

    # Face index -> vertex index tuples (shared by rest and posed mesh)
    faces = [tuple(v.index for v in f.verts) for f in bm_rest.faces]

    # ---------- classify boundary/interior (topology-only, pose-independent) ----------
    in_region = [w > weight_threshold for w in weight]
    boundary = []
    interior = []
    for i in range(n_verts):
        if not in_region[i]:
            continue
        is_b = False
        for e in bm_rest.verts[i].link_edges:
            other = e.other_vert(bm_rest.verts[i]).index
            if not in_region[other]:
                is_b = True
                break
            if len(e.link_faces) < 2:
                is_b = True
                break
        (boundary if is_b else interior).append(i)

    bm_rest.free()

    if not interior:
        return {"boundary": boundary, "interior": interior,
                "iterations": 0, "converged": True,
                "rejected": 0, "rolled_back": False, "posed": True}

    # ---------- get posed (deformed) coordinates via depsgraph ----------
    depsgraph = bpy.context.evaluated_depsgraph_get()
    obj_eval = obj.evaluated_get(depsgraph)
    mesh_eval = obj_eval.to_mesh()
    try:
        if len(mesh_eval.vertices) != n_verts:
            raise RuntimeError(
                "Evaluated mesh vertex count differs from original; "
                "cannot map deformation back to shape key reliably."
            )
        posed = [v.co.copy() for v in mesh_eval.vertices]
    finally:
        obj_eval.to_mesh_clear()

    orig_posed = [c.copy() for c in posed]

    # ---------- precompute per-vertex deformation map (posed -> rest) ----------
    # The armature modifier is evaluated AFTER shape keys. For each vertex,
    # we need to move the shape-key coordinate such that, after deformation,
    # the posed vertex ends up at `target_posed`.
    #
    # The deformation at a vertex is a linear blend of bone matrices weighted
    # by the vertex's bone weights. We approximate the inverse as: the same
    # blend matrix inverted. This is exact for a single-bone vertex and a good
    # approximation for multi-bone vertices.
    #
    # We build the blend matrix per vertex by reading the vertex groups that
    # reference armature bones, then combining their pose bone matrices.
    deform_inv = _build_deform_inverse(obj, depsgraph, n_verts)

    # ---------- optional BVH of original posed surface ----------
    if project_to_surface:
        bvh_posed = _build_bvh_from_coords(faces, orig_posed)
    else:
        bvh_posed = None

    # ---------- overlap helpers (in posed space) ----------
    _allowed_cache = {}

    def allowed_set(i):
        s = _allowed_cache.get(i)
        if s is not None:
            return s
        s = set(adjacency[i])
        for n in adjacency[i]:
            s.update(adjacency[n])
        s.add(i)
        _allowed_cache[i] = s
        return s

    def build_kd():
        kd = KDTree(n_verts)
        for i, c in enumerate(posed):
            kd.insert(c, i)
        kd.balance()
        return kd

    kd = build_kd() if anti_overlap else None

    def overlaps(i, pos):
        for _co, other, _d in kd.find_range(pos, overlap_distance):
            if other not in allowed_set(i):
                return True
        return False

    # ---------- harmonic solve in posed space ----------
    smooth_set = interior if boundary_weight == 0.0 else interior + boundary
    boundary_set = set(boundary)
    rejected = 0
    converged = False
    iterations_done = 0

    for it in range(max_iterations):
        iterations_done = it + 1
        max_move = 0.0
        new_posed = {}

        for i in smooth_set:
            nbrs = adjacency[i]
            if not nbrs:
                continue
            acc = Vector((0.0, 0.0, 0.0))
            for n in nbrs:
                acc += posed[n]
            avg = acc / len(nbrs)
            if i in boundary_set:
                target = posed[i].lerp(avg, boundary_weight)
            else:
                target = avg

            if project_to_surface and bvh_posed is not None:
                loc, _n, _idx, _dist = bvh_posed.find_nearest(target)
                if loc is not None:
                    target = loc

            new_posed[i] = target

        for i, target in new_posed.items():
            old = posed[i]
            move = (target - old).length
            if move > max_move:
                max_move = move

            if anti_overlap:
                posed[i] = target
                if overlaps(i, target):
                    posed[i] = old
                    rejected += 1
                    continue
            else:
                posed[i] = target

        if anti_overlap:
            kd = build_kd()

        if max_move < tolerance:
            converged = True
            break

    # ---------- final self-intersection check in posed space ----------
    rolled_back = False
    if final_intersection_check:
        bvh = _build_bvh_from_coords(faces, posed)
        overlapping = bvh.overlap(bvh)
        real = []
        for a, b in overlapping:
            if a == b:
                continue
            if set(faces[a]) & set(faces[b]):
                continue
            real.append((a, b))
        if real:
            posed = orig_posed
            rolled_back = True

    # ---------- transfer posed displacement back to shape key ----------
    # Δposed = posed[i] - orig_posed[i]
    # Δshape_key = deform_inv[i] @ Δposed
    # (because posed = deform(shape_key), so moving posed by Δ requires
    #  moving shape_key by the inverse deformation applied to Δ)
    for i in range(n_verts):
        delta_posed = posed[i] - orig_posed[i]
        if delta_posed.length_squared == 0.0:
            continue
        delta_key = deform_inv[i] @ delta_posed
        key.data[i].co = key.data[i].co + delta_key

    obj.data.update()

    return {
        "boundary": boundary,
        "interior": interior,
        "iterations": iterations_done,
        "converged": converged,
        "rejected": rejected,
        "rolled_back": rolled_back,
        "posed": True,
    }


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _build_deform_inverse(obj, depsgraph, n_verts):
    """
    Return a list of 4x4 inverse deformation matrices, one per vertex,
    mapping a posed-space delta to a shape-key-space delta.

    For a vertex driven by a single bone this is the exact inverse of the
    bone's pose matrix relative to its rest matrix. For multi-bone vertices
    it's the inverse of the weighted blend (a good approximation).
    """
    from mathutils import Matrix

    arm_mods = [m for m in obj.modifiers if m.type == 'ARMATURE']
    if not arm_mods:
        # No armature: identity map (posed == shape-key space)
        return [Matrix.Identity(4)] * n_verts

    # Get rest and pose matrices for every bone used by the object
    arm_objs = []
    for m in arm_mods:
        if m.object is not None and m.use_vertex_groups:
            arm_objs.append(m.object)

    if not arm_objs:
        return [Matrix.Identity(4)] * n_verts

    # bone_name -> 4x4 matrix that transforms a rest-space vertex to posed space
    # (matrix_world_pose @ matrix_world_rest_inverse). We use the armature's
    # evaluated pose so the current frame's pose is captured.
    bone_deform = {}
    bone_deform_inv = {}
    for arm in arm_objs:
        arm_eval = arm.evaluated_get(depsgraph)
        for pb in arm.pose.bones:
            name = pb.name
            rest = arm.data.bones[name].matrix_local
            pose = arm_eval.pose.bones[name].matrix
            # Deformation in armature space: pose @ rest^-1
            deform = pose @ rest.inverted()
            bone_deform[name] = deform
            bone_deform_inv[name] = deform.inverted()

    # Per-vertex weighted inverse
    # Vertex group name -> bone name (usually identical, but respect naming)
    group_names = {vg.index: vg.name for vg in obj.vertex_groups}

    deform_inv = []
    for v in obj.data.vertices:
        acc = Matrix(((0, 0, 0, 0), (0, 0, 0, 0),
                      (0, 0, 0, 0), (0, 0, 0, 0)))
        total_w = 0.0
        for g in v.groups:
            gname = group_names.get(g.group)
            if gname is None:
                continue
            inv = bone_deform_inv.get(gname)
            if inv is None:
                continue
            w = g.weight
            if w <= 0.0:
                continue
            for r in range(4):
                for c in range(4):
                    acc[r][c] += inv[r][c] * w
            total_w += w
        if total_w > 0.0:
            for r in range(4):
                for c in range(4):
                    acc[r][c] /= total_w
            deform_inv.append(acc)
        else:
            deform_inv.append(Matrix.Identity(4))

    return deform_inv


def _build_bvh_from_coords(faces, coords):
    """Build a BVHTree from face index tuples and a coordinate list."""
    bm = bmesh.new()
    verts = [bm.verts.new(co) for co in coords]
    bm.verts.ensure_lookup_table()
    for f in faces:
        try:
            bm.faces.new([verts[i] for i in f])
        except ValueError:
            pass  # duplicate face or degenerate; skip
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh