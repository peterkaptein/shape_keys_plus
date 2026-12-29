import bpy

import bpy
import bmesh
from mathutils import Vector, Matrix

from ...system.utils.blender_refresh_functions import recalculate_meshes


CORRECTIVE_SMOOTH="smoother_A"
LAPCACIAN_SMOOTH="smoother_B"

def set_laplacian_smooth(
    obj,
    vertex_group_name,
    repeat=3,
    factor=0.2,
    border=0.0,
    preserve_volume=False,
):

    set_variables=False

    if obj.type != 'MESH':
        raise TypeError("obj must be a MESH object")
    vg = obj.vertex_groups.get(vertex_group_name)
    if vg is None:
        raise ValueError(f"Vertex group '{vertex_group_name}' not found")

    mod = obj.modifiers.get(LAPCACIAN_SMOOTH)
    if mod is None:
        mod = obj.modifiers.new(name=LAPCACIAN_SMOOTH, type='LAPLACIANSMOOTH')
        set_variables=True
    if mod.type != 'LAPLACIANSMOOTH':
        raise ValueError("A non-Laplacian modifier named 'smoother' exists")

    mod.vertex_group = vertex_group_name
    if set_variables:
        mod.iterations = repeat
        mod.lambda_factor = factor
        mod.lambda_border = border
        mod.use_volume_preserve = preserve_volume
        mod.use_normalized = False

    return mod

import bpy


def set_corrective_smooth(
    obj,
    vertex_group_name=None,
    factor=0.5,
    iterations=5,
    scale=1.0,
    smooth_type='SIMPLE',
    rest_source='ORCO',
    use_only_smooth=True,
    use_pin_boundary=False,
    use_bind=False,
):

    set_variables=False
 
    if obj.type != 'MESH':
        raise TypeError("obj must be a MESH object")

    if vertex_group_name is not None:
        vg = obj.vertex_groups.get(vertex_group_name)
        if vg is None:
            set_variables=True
            raise ValueError(f"Vertex group '{vertex_group_name}' not found")

    mod = obj.modifiers.get(CORRECTIVE_SMOOTH)
    if mod is None:
        mod = obj.modifiers.new(name=CORRECTIVE_SMOOTH,
                                type='CORRECTIVE_SMOOTH')
    if mod.type != 'CORRECTIVE_SMOOTH':
        raise ValueError(
            "A non-Corrective-Smooth modifier named 'smoother_corrective' exists"
        )

    mod.vertex_group = vertex_group_name or ""
    if set_variables:
        mod.factor = factor
        mod.iterations = iterations
        mod.scale = scale
        mod.smooth_type = smooth_type
        mod.rest_source = rest_source
        mod.use_only_smooth = use_only_smooth
        mod.use_pin_boundary = use_pin_boundary

    if use_bind and rest_source == 'BIND':
        # Bind captures the current evaluated pose as the rest shape.
        # Must be called after the modifier exists and the pose is set.
        try:
            mod.bind()
        except RuntimeError:
            # bind() can fail if there's no armature/deformation to bind to
            pass

    return mod

def _build_deform_inverse(obj, depsgraph, n_verts):

    arm_mods = [m for m in obj.modifiers if m.type == 'ARMATURE']
    arm_objs = []
    for m in arm_mods:
        if m.object is not None and m.use_vertex_groups:
            arm_objs.append(m.object)

    if not arm_objs:
        return [Matrix.Identity(4)] * n_verts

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
        else:
            deform_inv.append(Matrix.Identity(4))
    return deform_inv


def add_correctivelaplacian_smooth_to_shapekey(
    obj,
    shape_key_name=None,
    frame=None,
    weight=1.0,
):

    if obj.type != 'MESH':
        raise TypeError("obj must be a MESH object")
    if not obj.data.shape_keys:
        raise ValueError("Object has no shape keys")


    laplacian_smoother = obj.modifiers.get(LAPCACIAN_SMOOTH)
    corrective_smoother = obj.modifiers.get(CORRECTIVE_SMOOTH)

    # ---- target shape key ----
    key_blocks = obj.data.shape_keys.key_blocks
    if shape_key_name is None:
        active_idx = obj.active_shape_key_index
        if active_idx < 0 or active_idx >= len(key_blocks):
            raise ValueError("No active shape key selected")
        target_key = key_blocks[active_idx]
    else:
        target_key = key_blocks.get(shape_key_name)
        if target_key is None:
            raise ValueError(f"Shape key '{shape_key_name}' not found")

    if target_key == obj.data.shape_keys.reference_key:
        raise ValueError("Cannot modify the Basis shape key")

    # ---- sample pose ----
    if frame is not None:
        bpy.context.scene.frame_set(frame)
    frame = bpy.context.scene.frame_current
    n_verts = len(obj.data.vertices)

    # 1. posed_plain (smoother off)
    laplacian_smoother.show_viewport = False
    corrective_smoother.show_viewport = False

    # Reflect result in meshes
    recalculate_meshes()

    desgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(desgraph)
    evaluated_mesh = evaluated.to_mesh()
    try:
        if len(evaluated_mesh.vertices) != n_verts:
            raise RuntimeError("Vertex count changed by a modifier")
        posed_plain = [v.co.copy() for v in evaluated_mesh.vertices]
    finally:
        evaluated.to_mesh_clear()

    # 2. posed_smooth (smoother on)
    laplacian_smoother.show_viewport = True
    corrective_smoother.show_viewport = True

    # Reflect result in meshes
    recalculate_meshes()

    desgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(desgraph)
    evaluated_mesh = evaluated.to_mesh()

    # Has done its job. Hide.
    laplacian_smoother.show_viewport = False
    corrective_smoother.show_viewport = False

    try:
        posed_smooth = [v.co.copy() for v in evaluated_mesh.vertices]
    finally:
        evaluated.to_mesh_clear()

    # 3. posed-space delta
    delta_posed = [posed_smooth[i] - posed_plain[i] for i in range(n_verts)]

    # 4. per-vertex inverse deformation (4x4); we use its 3x3 linear part
    deform_inverted = _build_deform_inverse(obj, desgraph, n_verts)

    # 5. add rest-space delta to the target shape key
    for i in range(n_verts):
        linear_inv = deform_inverted[i].to_3x3()
        delta_rest = (linear_inv @ delta_posed[i]) * weight
        target_key.data[i].co = target_key.data[i].co + delta_rest

    obj.data.update()
    return target_key