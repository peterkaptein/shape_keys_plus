import bpy  # type: ignore
from mathutils.bvhtree import BVHTree  # type: ignore

from ...DAZ_helpers.utils.checks_functions import is_same_daz_base_type


def get_vertice_count(obj,context):
    depsgraph = context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    count = len(eval_obj.data.vertices)
    return count

def get_face_count(obj,context):
    count = len(obj.data.polygons)
    return count

def get_reduced_face_count(obj,context):
    depsgraph = context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(depsgraph)
    count = len(eval_obj.data.polygons)
    return count

def transfer_vertex_weights(source_obj, target_obj, replace_existing=True):

    if is_same_daz_base_type(source_obj, target_obj):
        # No action required
        return 

    if source_obj.type != "MESH" or target_obj.type != "MESH":
        print("Both objects must be mesh objects")
        return []

    # Get source and target meshes

    source_vertex_groups = [vg.name for vg in source_obj.vertex_groups]

    if not source_vertex_groups:
        print("Source object has no vertex groups to transfer")
        return []

    # Cleanup target
    for group_name in source_vertex_groups:
        target_group = target_obj.vertex_groups.get(group_name)

        if target_group and replace_existing:
            target_obj.vertex_groups.remove(target_group)

    bpy.ops.object.select_all(action="DESELECT")  # deselecting everything
    target_obj.select_set(True)  # selecting target
    source_obj.select_set(True)  # selecting source
    bpy.context.view_layer.objects.active = target_obj  # setting target as active

    bpy.ops.paint.weight_paint_toggle()  # entering Weight Paint mode
    bpy.ops.object.data_transfer(
        use_reverse_transfer=True,
        data_type="VGROUP_WEIGHTS",
        layers_select_src="NAME",
        layers_select_dst="ALL",
    )  # transferring weights
    bpy.ops.paint.weight_paint_toggle()  # exit Weight Paint Mode

    # Update the mesh
    target_obj.data.update()

    return source_vertex_groups


def transfer_vertex_weights_barycentric(
    source_obj, target_obj, replace_existing=True, max_distance=1.0
):
    """
    Improved version with barycentric interpolation for smoother weight transfer.
    """

    if source_obj.type != "MESH" or target_obj.type != "MESH":
        raise ValueError("Both objects must be mesh objects")

    source_mesh = source_obj.data
    target_mesh = target_obj.data

    source_bvh = BVHTree.FromObject(source_obj, bpy.context.evaluated_depsgraph_get())

    source_matrix_inv = source_obj.matrix_world.inverted()
    target_matrix = target_obj.matrix_world

    # Pre-compute vertex weights for all source vertices
    def get_vertex_weight(source_group, vert_idx):
        try:
            return source_group.weight(vert_idx)
        except RuntimeError:
            return 0.0

    def barycentric_weights(p, a, b, c):
        """Compute barycentric coordinates for point p in triangle abc."""
        v0 = b - a
        v1 = c - a
        v2 = p - a

        d00 = v0.dot(v0)
        d01 = v0.dot(v1)
        d11 = v1.dot(v1)
        d20 = v2.dot(v0)
        d21 = v2.dot(v1)

        denom = d00 * d11 - d01 * d01
        if abs(denom) < 1e-10:
            return (1.0, 0.0, 0.0)  # Degenerate triangle

        v = (d11 * d20 - d01 * d21) / denom
        w = (d00 * d21 - d01 * d20) / denom
        u = 1.0 - v - w

        return (u, v, w)

    source_vertex_groups = [vg.name for vg in source_obj.vertex_groups]

    if not source_vertex_groups:
        print("Source object has no vertex groups to transfer")
        return []

    transferred_groups = []

    for group_name in source_vertex_groups:
        source_group = source_obj.vertex_groups.get(group_name)
        if not source_group:
            continue

        target_group = target_obj.vertex_groups.get(group_name)

        if target_group:
            if replace_existing:
                target_obj.vertex_groups.remove(target_group)
                target_group = target_obj.vertex_groups.new(name=group_name)
            else:
                print(f"Skipping '{group_name}' - already exists in target")
                continue
        else:
            target_group = target_obj.vertex_groups.new(name=group_name)

        for target_vert_idx, target_vert in enumerate(target_mesh.vertices):
            world_co = target_matrix @ target_vert.co
            source_local_co = source_matrix_inv @ world_co

            location, normal, face_index, distance = source_bvh.find_nearest(
                source_local_co
            )

            if location is None or distance > max_distance:
                continue

            source_face = source_mesh.polygons[face_index]
            face_vert_indices = list(source_face.vertices)

            if len(face_vert_indices) == 3:
                # Triangle - use barycentric interpolation
                a = source_mesh.vertices[face_vert_indices[0]].co
                b = source_mesh.vertices[face_vert_indices[1]].co
                c = source_mesh.vertices[face_vert_indices[2]].co

                u, v, w = barycentric_weights(location, a, b, c)

                weight_a = get_vertex_weight(source_group, face_vert_indices[0])
                weight_b = get_vertex_weight(source_group, face_vert_indices[1])
                weight_c = get_vertex_weight(source_group, face_vert_indices[2])

                interpolated_weight = u * weight_a + v * weight_b + w * weight_c
            else:
                # N-gon - use closest vertex approach as fallback
                closest_idx = None
                closest_dist = float("inf")
                for vi in face_vert_indices:
                    dist = (source_mesh.vertices[vi].co - location).length
                    if dist < closest_dist:
                        closest_dist = dist
                        closest_idx = vi

                interpolated_weight = (
                    get_vertex_weight(source_group, closest_idx)
                    if closest_idx is not None
                    else 0.0
                )

            if interpolated_weight > 0.001:  # Threshold to avoid tiny weights
                target_group.add([target_vert_idx], interpolated_weight, "REPLACE")

        transferred_groups.append(group_name)
        print(f"Transferred vertex group: '{group_name}'")

    target_mesh.update()
    return transferred_groups
