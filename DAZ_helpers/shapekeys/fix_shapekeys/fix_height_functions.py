import bmesh
import bpy
from mathutils import Vector

from ....system.utils.blender_refresh_functions import recalculate_meshes
from ...shapekeys.object_position_rotation_functions import (
    set_parent_armature_position,
)
from .fix_vertex_positions import select_bodypart


def measureHeight(reference_obj,axis):
    axis_idx = {'X': 0, 'Y': 1, 'Z': 2}[axis.upper()]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    
    ref_eval = reference_obj.evaluated_get(depsgraph)
    ref_mesh = ref_eval.to_mesh()
    try:
        mat = reference_obj.matrix_world
        zs = [(mat @ v.co)[axis_idx] for v in ref_mesh.vertices]
        ref_height = max(zs) - min(zs)
    finally:
        ref_eval.to_mesh_clear() 

        
    return ref_height


def scale_bodypart(target_obj: bpy.types.Object,
    target_key: str,
    selector_group_name: str,
    selector_group_scale_name):

    old_mode=set_parent_armature_position(target_obj,"REST")
    select_bodypart(target_obj,selector_group_name,edit_mode=False)

    selector_group_scale_name=selector_group_scale_name or selector_group_name

    # ── 2. Target height in Object Mode, with body size blended in ─
    keys = target_obj.data.shape_keys.key_blocks

    # Temporarily set body size to 1 to measure its effect.
    # (We restore all key values afterward so the scene is unchanged.)
    saved = {kb.name: kb.value for kb in keys}
    for kb in keys:
        kb.value = 0.0

    # All keys zero give default object
    default_width=measure_selected_height(target_obj,"X")
    
    target_key.value=1
    target_key_width=measure_selected_height(target_obj,"X")

    # Restore key values before entering Edit Mode
    for name, v in saved.items():
        keys[name].value = v

    scale=default_width/target_key_width

    # ── 3. Edit Mode: blend target key in with add=True, scaled ───
    view_layer = bpy.context.view_layer
    view_layer.objects.active = target_obj
    target_obj.select_set(True)
    
    keys = target_obj.data.shape_keys.key_blocks

    # Make "Tall" the active shape key
    target_obj.active_shape_key_index = keys.find(target_key.name)
    bpy.ops.object.mode_set(mode='EDIT')
    select_bodypart(target_obj,selector_group_scale_name,edit_mode=True)
    scale_selected_vertices(scale)
    bpy.ops.object.mode_set(mode='OBJECT')

    set_parent_armature_position(target_obj,old_mode)


def scale_selected_vertices(
    scale: float | tuple[float, float, float] = 1.0,
    *,
    pivot: str = 'MEDIAN_POINT',
    use_proportional: bool | None = None,
) -> bool:
    obj = bpy.context.edit_object
    if obj is None or obj.type != 'MESH':
        return False

    # Normalize scale to a Vector
    if isinstance(scale, (int, float)):
        s = Vector((float(scale),) * 3)
    else:
        if len(scale) != 3:
            raise ValueError("scale tuple must have 3 components")
        s = Vector(scale)

    if s == Vector((1.0, 1.0, 1.0)):
        return True   # no-op

    # Pivot point must be set via the scene tool settings
    scene = bpy.context.scene
    ts = scene.tool_settings
    prev_pivot = ts.transform_pivot_point
    ts.transform_pivot_point = pivot

    # Proportional editing state
    prev_prop = ts.use_proportional_edit
    prop_enabled = prev_prop if use_proportional is None else use_proportional
    if use_proportional is not None:
        ts.use_proportional_edit = use_proportional

    try:
        # Run the operator with a minimal context override so it works
        # from scripts/operators too. In the UI context the override is
        # a no-op, but in headless contexts it's what makes it run.
        with bpy.context.temp_override(
            active_object=obj,
            object=obj,
            selected_objects=[obj],
            selected_editable_objects=[obj],
        ):
            bpy.ops.transform.resize(
                value=tuple(s),
                orient_type='GLOBAL',
                use_proportional_edit=prop_enabled,
            )
    finally:
        ts.transform_pivot_point = prev_pivot
        ts.use_proportional_edit = prev_prop

    return True

def measure_selected_height(
    obj: bpy.types.Object,
    axis: str = "Z",
) -> float:

    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    
    ref_eval = obj.evaluated_get(depsgraph)
    ref_mesh = ref_eval.to_mesh()

    axis = axis.upper()
    axis_idx = {'X': 0, 'Y': 1, 'Z': 2}[axis]

    # Gather selected vertex coords in local space
    coords = [v.co.copy() for v in ref_mesh.vertices if v.select]
    
    # Transform to world space if requested
    mw = obj.matrix_world
    coords = [(mw @ c)[axis_idx] for c in coords]

    lo = min(coords)
    hi = max(coords)
    return hi - lo


def match_height_via_blend_from_shape(
    target_obj: bpy.types.Object,
    target_key_name: str,
    body_size_key_name: str,
    selector_group_scale_name:str,
    *,
    axis: str = "Z",
) -> float:
    
    old_mode=set_parent_armature_position(target_obj,"REST")

    # ── 2. Target height in Object Mode, with body size blended in ─
    keys = target_obj.data.shape_keys.key_blocks
    bodysizer_key = keys[body_size_key_name]
    target_key = keys[target_key_name]


    select_bodypart(target_obj,selector_group_scale_name,edit_mode=False)

    # Temporarily set body size to 1 to measure its effect.
    # (We restore all key values afterward so the scene is unchanged.)
    saved = {kb.name: kb.value for kb in keys}
    for kb in keys:
        if kb.name=="Basis":continue
        kb.value = 0.0
    
    recalculate_meshes() # measureHeight  measure_selected_height

    # All keys zero give default object
    default_height=measure_selected_height(target_obj,axis)
    
    target_key.value=1  
    target_key.mute=False
    bodysizer_key.value = 1.0
    bodysizer_key.mute=False
    recalculate_meshes()
    
    scaler_height=measure_selected_height(target_obj,axis)
    
    bodysizer_key.value = 0
    target_key.value=1
    recalculate_meshes()

    target_key_height=measure_selected_height(target_obj,axis) #measure_selected_height

    # Restore key values before entering Edit Mode
    for name, v in saved.items():
        keys[name].value = v

    print("default_height",default_height,"scaler_height",scaler_height,"target_key_height",target_key_height)
    height_diff_scaler_default= (scaler_height-target_key_height)
    height_diff_SK_default=default_height-target_key_height
    

    scale=height_diff_SK_default/height_diff_scaler_default*1.03

    # ── 3. Edit Mode: blend target key in with add=True, scaled ───
    view_layer = bpy.context.view_layer
    prev_active = view_layer.objects.active
    view_layer.objects.active = target_obj
    target_obj.select_set(True)
    
    keys = target_obj.data.shape_keys.key_blocks

    # Make "Tall" the active shape key
    target_obj.active_shape_key_index = keys.find(target_key_name)
    bpy.ops.object.mode_set(mode='EDIT')
    
    try:
        bpy.ops.mesh.select_all(action='SELECT')

        # Pull the key's deformation into the edit buffer at the
        # *scaled* factor. add=True means "add to the current edit
        # coords", which are the base mesh. So the edit buffer becomes:
        #   edit = basis + key_delta * (value * scale)
        # Setting value=1 and blend=scale gives edit = basis + delta*scale.
        bpy.ops.mesh.blend_from_shape(
            shape=body_size_key_name,
            blend=scale,
            add=True,
        )

        # Push the edit buffer back into the key
        bm = bmesh.from_edit_mesh(target_obj.data)
        try:
            for i, v in enumerate(bm.verts):
                target_key.data[i].co = v.co
        finally:
            bm.free()

    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
        if prev_active is not None:
            view_layer.objects.active = prev_active

    set_parent_armature_position(target_obj,old_mode)
    return scale


def fix_body_size(selected_object,target_key_name):       # the key you want to scale
    body_size_key_name="body_height"
    selector_group_scale_name="selector_body_sizer"

    match_height_via_blend_from_shape(
        target_obj=selected_object,
        target_key_name=target_key_name,  # the key you want to scale
        selector_group_scale_name= selector_group_scale_name,        
        body_size_key_name=body_size_key_name, 
    )

    body_size_key_name="body_width"

    match_height_via_blend_from_shape(
        target_obj=selected_object,
        target_key_name=target_key_name,          # the key you want to scale
        body_size_key_name=body_size_key_name,
        selector_group_scale_name= selector_group_scale_name,
        axis="X"
    )
