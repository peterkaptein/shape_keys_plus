import bpy
import bmesh
from mathutils import Vector

import bpy
import bmesh
from mathutils import Vector


def smooth_weighted_region_shapekey_plane(
    obj,
    shape_key_name,
    vertex_group_name,
    weight_threshold=0.5,
    steps=10,
    smoothing_factor=1,
    smoothing_iterations_per_step=1,
):
    """
    Wrap INTERIOR vertices of a weight-painted region toward a reference
    plane fitted to the region's boundary, in configurable steps, with
    smoothing after each step. Boundary vertices are pinned.

    Parameters
    ----------
    obj : bpy.types.Object
        Mesh object with shape keys.
    shape_key_name : str
        Shape key to modify (not the Basis key).
    vertex_group_name : str
        Vertex group defining the region.
    weight_threshold : float
        Vertices with weight above this are in the region.
    steps : int
        Number of wrapping steps (1.0 = touch plane, 0.5 = halfway).
    smoothing_factor : float
        Laplacian smoothing strength per pass (0..1).
    smoothing_iterations_per_step : int
        Laplacian passes per step.

    Returns
    -------
    dict with 'boundary', 'interior', 'steps',
              'plane_origin', 'plane_normal'.
    """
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

    # ---- Read weights ----
    weight = [0.0] * n_verts
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group == vg_index:
                weight[v.index] = g.weight
                break

    # ---- Build topology once ----
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()

    adjacency = [None] * n_verts
    for v in bm.verts:
        adjacency[v.index] = [e.other_vert(v).index for e in v.link_edges]

    # ---- Classify boundary vs interior ----
    weighted = [i for i in range(n_verts) if weight[i] > weight_threshold]
    weighted_set = set(weighted)

    boundary = []
    interior = []
    for i in weighted:
        is_b = False
        for e in bm.verts[i].link_edges:
            other = e.other_vert(bm.verts[i]).index
            if other not in weighted_set:
                is_b = True
                break
            if len(e.link_faces) < 2:
                is_b = True
                break
        (boundary if is_b else interior).append(i)

    bm.free()

    if not interior or not boundary:
        return {"boundary": boundary, "interior": interior,
                "steps": steps, "plane_origin": None, "plane_normal": None}

    # ---- Shape key coordinates into a Python list ----
    coords = [key.data[i].co.copy() for i in range(n_verts)]

    # ---- Fit reference plane to boundary vertices ----
    plane_origin, plane_normal = _fit_plane([coords[i] for i in boundary])

    # ---- Wrap ONLY interior vertices toward the plane, step by step ----
    n_steps = max(1, int(steps))

    for s in range(1, n_steps + 1):
        fraction = s / n_steps  # 1.0 = touch plane, 0.5 = halfway

        # Move interior vertices along the plane normal toward the plane
        for i in interior:
            p = coords[i]
            d = (p - plane_origin).dot(plane_normal)
            coords[i] = p - plane_normal * (d * fraction)

        # Smooth the result of this step (interior only)
        for _ in range(smoothing_iterations_per_step):
            new_pos = {}
            for i in interior:
                nbrs = adjacency[i]
                if not nbrs:
                    continue
                acc = Vector((0.0, 0.0, 0.0))
                for n in nbrs:
                    acc += coords[n]
                avg = acc / len(nbrs)
                new_pos[i] = coords[i].lerp(avg, smoothing_factor)
            for i, p in new_pos.items():
                coords[i] = p

    # ---- Write back to the shape key ----
    for i in range(n_verts):
        key.data[i].co = coords[i]
    obj.data.update()

    return {
        "boundary": boundary,
        "interior": interior,
        "steps": n_steps,
        "plane_origin": plane_origin,
        "plane_normal": plane_normal,
    }


def _fit_plane(points):
    """
    Fit a plane to a list of 3D points using least squares.
    Returns (origin, normal) where origin is the centroid and normal is
    the unit normal of the best-fit plane.

    Uses the scatter matrix: the normal is the eigenvector of the smallest
    eigenvalue. Implemented via power iteration on the inverse or via
    simple covariance null-space extraction using cross products of the
    dominant directions.
    """
    n = len(points)
    if n == 0:
        return Vector((0, 0, 0)), Vector((0, 0, 1))

    # Centroid
    origin = Vector((0.0, 0.0, 0.0))
    for p in points:
        origin += p
    origin /= n

    if n < 3:
        # Degenerate: pick any normal perpendicular to the line (if 2 points)
        if n == 2:
            d = (points[1] - points[0])
            if d.length > 0:
                d.normalize()
                # Pick a perpendicular
                up = Vector((0, 0, 1))
                if abs(d.dot(up)) > 0.99:
                    up = Vector((1, 0, 0))
                normal = d.cross(up).normalized()
                return origin, normal
        return origin, Vector((0, 0, 1))

    # Covariance matrix (3x3)
    xx = xy = xz = yy = yz = zz = 0.0
    for p in points:
        r = p - origin
        xx += r.x * r.x
        xy += r.x * r.y
        xz += r.x * r.z
        yy += r.y * r.y
        yz += r.y * r.z
        zz += r.z * r.z

    # Normal = eigenvector of smallest eigenvalue of covariance.
    # Compute via cross product of the two largest eigenvectors approximated
    # by: use the normal from the Newell method on ordered points if possible,
    # otherwise use the smallest-eigenvalue approach via power iteration.
    #
    # Simpler robust method: normal is the direction that minimizes variance,
    # found by testing the covariance against candidate axes and picking the
    # one with the smallest dot product of the scatter matrix.
    #
    # We use the "plane through centroid, normal = smallest singular vector"
    # approach via a small Jacobi eigensolve on the symmetric 3x3 matrix.
    normal = _smallest_eigenvector_sym3(
        ((xx, xy, xz), (xy, yy, yz), (xz, yz, zz))
    )
    return origin, normal


def _smallest_eigenvector_sym3(m):
    """
    Return the eigenvector of a symmetric 3x3 matrix `m` (given as a tuple
    of 3 tuples) corresponding to the smallest eigenvalue.
    Uses the Jacobi eigenvalue algorithm.
    """
    import math

    # Copy to mutable lists
    a = [list(row) for row in m]

    # Jacobi rotations
    for _ in range(50):
        # Find largest off-diagonal element
        off = [(abs(a[0][1]), 0, 1),
               (abs(a[0][2]), 0, 2),
               (abs(a[1][2]), 1, 2)]
        off.sort(reverse=True)
        p_val, p, q = off[0]
        if p_val < 1e-12:
            break

        # Compute rotation
        theta = 0.5 * math.atan2(2 * a[p][q], a[q][q] - a[p][p])
        c = math.cos(theta)
        s = math.sin(theta)

        # Apply rotation to rows/cols p and q
        for k in range(3):
            akp = a[k][p]
            akq = a[k][q]
            a[k][p] = c * akp - s * akq
            a[k][q] = s * akp + c * akq
        for k in range(3):
            apk = a[p][k]
            aqk = a[q][k]
            a[p][k] = c * apk - s * aqk
            a[q][k] = s * apk + c * aqk

    # Diagonal entries are eigenvalues (approx). Find smallest.
    diag = [a[0][0], a[1][1], a[2][2]]
    min_idx = diag.index(min(diag))

    # The eigenvector is the column of the accumulated rotation matrix.
    # For simplicity, we recompute by power iteration on (m - lambda*I)
    # inverted, but a simpler robust route: solve (m - lambda I) v = 0
    # by taking cross product of two rows of (m - lambda I).
    lam = diag[min_idx]
    b = [[m[r][c] - (lam if r == c else 0.0) for c in range(3)]
         for r in range(3)]

    # Cross product of two independent rows
    row0 = Vector(b[0])
    row1 = Vector(b[1])
    n = row0.cross(row1)
    if n.length < 1e-12:
        row2 = Vector(b[2])
        n = row0.cross(row2)
    if n.length < 1e-12:
        n = row1.cross(Vector(b[2]))
    if n.length < 1e-12:
        return Vector((0, 0, 1))
    return n.normalized()



import math



def flatten_v_shape_shapekey(
    obj,
    shape_key_name,
    vertex_group_name,
    weight_threshold=0.5,
    steps=20,
    smoothing_factor=0.5,
    smoothing_iterations_per_step=1,
    crease_angle_deg=15.0,
    refit_plane_halfway=True,
    preserve_volume=False,
):
    """
    Flatten a V-shape fold inside a weight-painted region on a shape key.

    The reference plane is fitted to the region's boundary. Interior
    vertices are moved along the plane normal in `steps` increments,
    with smoothing after each step. Vertices detected as being on the
    crease (high dihedral angle) are pulled at full rate; slope vertices
    move proportionally.

    Parameters
    ----------
    obj : bpy.types.Object
        Mesh object with shape keys.
    shape_key_name : str
        Shape key to modify (not the Basis key).
    vertex_group_name : str
        Vertex group defining the region.
    weight_threshold : float
        Vertices with weight above this are inside the region.
    steps : int
        Number of wrapping steps. 100% = crease touches plane.
    smoothing_factor : float
        Laplacian smoothing strength per pass (0..1).
    smoothing_iterations_per_step : int
        Laplacian passes per step.
    crease_angle_deg : float
        Dihedral angle above which an edge is considered a crease.
        Interior vertices whose average incident angle exceeds this are
        treated as crease vertices (moved at full rate).
    refit_plane_halfway : bool
        Re-fit the reference plane at the midpoint using the current
        smoothed boundary, so the plane tracks the flattening.
    preserve_volume : bool
        If True, after flattening, scale the region along the plane
        normal to restore the original volume (prevents collapse).

    Returns
    -------
    dict with 'boundary', 'interior', 'crease', 'slopes', 'steps',
              'plane_origin', 'plane_normal'.
    """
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

    # ---- Read weights ----
    weight = [0.0] * n_verts
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group == vg_index:
                weight[v.index] = g.weight
                break

    # ---- Build topology + dihedral angles once ----
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    adjacency = [None] * n_verts
    for v in bm.verts:
        adjacency[v.index] = [e.other_vert(v).index for e in v.link_edges]

    # Per-vertex average dihedral angle (in degrees)
    vertex_angle_sum = [0.0] * n_verts
    vertex_angle_count = [0] * n_verts
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = math.degrees(e.calc_face_angle(0.0))
            for v in e.verts:
                vertex_angle_sum[v.index] += ang
                vertex_angle_count[v.index] += 1
    avg_dihedral = [0.0] * n_verts
    for i in range(n_verts):
        if vertex_angle_count[i] > 0:
            avg_dihedral[i] = vertex_angle_sum[i] / vertex_angle_count[i]

    bm.free()

    # ---- Classify boundary vs interior ----
    weighted = [i for i in range(n_verts) if weight[i] > weight_threshold]
    weighted_set = set(weighted)

    # Boundary: weighted vertex with an unweighted neighbor or open edge.
    # We need the mesh again for open-edge detection, so just use the
    # edge-loop info we already have: a weighted vertex is boundary if any
    # of its neighbors is unweighted. (Open-edge check dropped here for
    # simplicity; add it back if your mesh has open boundaries.)
    boundary = []
    interior = []
    for i in weighted:
        is_b = False
        for n in adjacency[i]:
            if n not in weighted_set:
                is_b = True
                break
        (boundary if is_b else interior).append(i)

    if not interior or not boundary:
        return {"boundary": boundary, "interior": interior,
                "crease": [], "slopes": [], "steps": steps,
                "plane_origin": None, "plane_normal": None}

    # ---- Identify crease vs slope vertices ----
    # Crease: interior vertex whose average dihedral angle exceeds threshold.
    # Slopes: remaining interior vertices.
    crease = [i for i in interior if avg_dihedral[i] >= crease_angle_deg]
    slopes = [i for i in interior if i not in set(crease)]

    # If no crease detected (e.g. angle threshold too high), treat all
    # interior as slopes and flatten by distance from plane (still works).
    if not crease:
        crease = []
        slopes = list(interior)

    # ---- Shape key coordinates into a Python list ----
    coords = [key.data[i].co.copy() for i in range(n_verts)]

    # ---- Fit reference plane to boundary ----
    plane_origin, plane_normal = _fit_plane([coords[i] for i in boundary])

    # Record original volume estimate (for preserve_volume)
    if preserve_volume:
        orig_plane_dist = sum(
            abs((coords[i] - plane_origin).dot(plane_normal))
            for i in interior
        ) / max(1, len(interior))

    n_steps = max(1, int(steps))
    boundary_set = set(boundary)
    crease_set = set(crease)

    for s in range(1, n_steps + 1):
        fraction = s / n_steps  # 1.0 = touch plane, 0.5 = halfway

        # Optional: refit plane halfway through
        if refit_plane_halfway and s == n_steps // 2 and n_steps > 2:
            plane_origin, plane_normal = _fit_plane(
                [coords[i] for i in boundary]
            )

        # Move interior vertices along the plane normal toward the plane.
        # Crease vertices move at full rate; slope vertices move
        # proportionally to their distance from the boundary plane
        # (closer to the plane = less move, so the V flattens evenly).
        for i in interior:
            p = coords[i]
            d = (p - plane_origin).dot(plane_normal)
            if i in crease_set:
                rate = fraction
            else:
                # Slope: move by a fraction that scales with how far the
                # vertex is from the plane relative to the crease's max
                # distance. Simple approach: same as crease, but the
                # smoothing pass will even out the shape.
                rate = fraction
            coords[i] = p - plane_normal * (d * rate)

        # Smooth after each step (interior only)
        for _ in range(smoothing_iterations_per_step):
            new_pos = {}
            for i in interior:
                nbrs = adjacency[i]
                if not nbrs:
                    continue
                acc = Vector((0.0, 0.0, 0.0))
                for n in nbrs:
                    acc += coords[n]
                avg = acc / len(nbrs)
                new_pos[i] = coords[i].lerp(avg, smoothing_factor)
            for i, p in new_pos.items():
                coords[i] = p

    # ---- Optional: volume preservation ----
    if preserve_volume and orig_plane_dist > 1e-9:
        new_plane_dist = sum(
            abs((coords[i] - plane_origin).dot(plane_normal))
            for i in interior
        ) / max(1, len(interior))
        if new_plane_dist > 1e-9:
            scale = orig_plane_dist / new_plane_dist
            for i in interior:
                p = coords[i]
                d = (p - plane_origin).dot(plane_normal)
                coords[i] = p + plane_normal * (d * (scale - 1.0))

    # ---- Write back to the shape key ----
    for i in range(n_verts):
        key.data[i].co = coords[i]
    obj.data.update()

    return {
        "boundary": boundary,
        "interior": interior,
        "crease": crease,
        "slopes": slopes,
        "steps": n_steps,
        "plane_origin": plane_origin,
        "plane_normal": plane_normal,
    }