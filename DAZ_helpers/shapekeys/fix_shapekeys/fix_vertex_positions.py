import re

import bmesh
import bpy
from mathutils import Vector

from ..object_position_rotation_functions import set_parent_armature_position


def set_keys_to_zero(target_obj):
    keys = target_obj.data.shape_keys.key_blocks
    saved = {kb.name: kb.value for kb in keys}
    for kb in keys:
        kb.value = 0.0

    return saved

def restore_keys(target_obj,saved):
    keys = target_obj.data.shape_keys.key_blocks
    for name, v in saved.items():
        keys[name].value = v

def selection_bounds_center(objects, *, mode="bbox"):
    """
    World-space center of a set of mesh objects.

    mode:
        "bbox"  → center of the combined world-space bounding box
        "median"→ average of object origins (world-space)
        "geom"  → average of every vertex position (world-space, exact CoM by vertex count)
    """
    if not objects:
        raise ValueError("no objects given")

    if mode == "median":
        total = Vector()
        for obj in objects:
            total += obj.matrix_world.translation
        return total / len(objects)

    if mode == "geom":
        total = Vector()
        count = 0
        for obj in objects:
            mw = obj.matrix_world
            for v in obj.data.vertices:
                total += mw @ v.co
                count += 1
        return total / count if count else Vector()

    # mode == "bbox"
    mins = Vector((float("inf"),) * 3)
    maxs = Vector((float("-inf"),) * 3)
    for obj in objects:
        mw = obj.matrix_world
        for corner in obj.bound_box:
            p = mw @ Vector(corner)
            for i in range(3):
                if p[i] < mins[i]: mins[i] = p[i]
                if p[i] > maxs[i]: maxs[i] = p[i]
    return (mins + maxs) * 0.5


def get_edit_selection_center():
    obj = bpy.context.edit_object
    if not obj:
        return None

    bm = bmesh.from_edit_mesh(obj.data)
    selected_coords = [obj.matrix_world @ v.co for v in bm.verts if v.select]
    
    if not selected_coords:
        return None
        
    # Sum and divide by count (arithmetic mean)
    return sum(selected_coords, Vector()) / len(selected_coords)


def move_selection_vertices_to_proportional(
    target_world,
    *,
    falloff: str = "SMOOTH",
    size: float = 0.25,
    connected_only: bool = True,
    steps=1
):

    obj = bpy.context.edit_object
    if obj is None or obj.type != 'MESH':
        raise RuntimeError("must be called in Edit Mode on a mesh")

    # Source point = Blender's gizmo center
    center = get_edit_selection_center()
    if center is None:
        raise RuntimeError("no vertices selected")

    delta_world = Vector(target_world) - center
    if delta_world.length == 0.0:
        return delta_world

    # Convert world-space delta into this object's local space so the
    # operator (which works in the active object's local space) applies
    # the correct magnitude.
    local_delta = obj.matrix_world.to_3x3().inverted() @ delta_world

    scene = bpy.context.scene
    ts = scene.tool_settings

    # Save
    prev_prop = ts.use_proportional_edit
    prev_falloff = ts.proportional_edit_falloff
    prev_size = ts.proportional_size
    prev_connected = ts.use_proportional_connected

    # Apply
    ts.use_proportional_edit = True
    ts.proportional_edit_falloff = falloff
    ts.proportional_size = size
    ts.use_proportional_connected = connected_only

    step = local_delta / steps


    try:
        # Run the translate operator with proportional editing on.
        # Since we're already in Edit Mode on the right object, an
        # explicit context override isn't needed in most UI contexts.
        with bpy.context.temp_override(
            active_object=obj,
            object=obj,
            selected_objects=[obj],
            selected_editable_objects=[obj],
        ):
            bpy.ops.transform.translate(
                value=step,
                orient_type='GLOBAL',
                use_proportional_edit=True,
                proportional_edit_falloff=falloff,
                proportional_size=size,
                use_proportional_connected=connected_only,
            )
        
        bm = bmesh.from_edit_mesh(obj.data)
        bm.normal_update()
        bmesh.update_edit_mesh(obj.data)

    finally:
        # Restore (in finally)
        ts.use_proportional_edit = prev_prop
        ts.proportional_edit_falloff = prev_falloff
        ts.proportional_size = prev_size
        ts.use_proportional_connected = prev_connected

    return delta_world

            
            
def select_bodypart(mesh_obj,vertex_gr_name, edit_mode=True):
    vg = mesh_obj.vertex_groups.get(vertex_gr_name)
    weights: dict[int, float] = {}
    for v in mesh_obj.data.vertices:
        for g in v.groups:
            if g.group == vg.index:
                weights[v.index] = g.weight
                break

    view_layer = bpy.context.view_layer
    view_layer.objects.active = mesh_obj
    mesh_obj.select_set(True)

    if edit_mode:
        bm = bmesh.from_edit_mesh(mesh_obj.data)
        try:
            
            # Enter Edit Mode so the selection propagates into the edit buffer     
            bpy.ops.mesh.select_all(action='DESELECT')
            
            for v in bm.verts:
                w = weights.get(v.index, 0.0)
                v.select = (w > 0.2)

        finally:
            print("Done selecting")
    else:
        # Object mode
        for v in mesh_obj.data.vertices:
            w = weights.get(v.index, 0.0)
            v.select = (w > 0.2)
    
def move_selected_to_target(target_obj,vertex_group_name,target_shapekey,size):

    mesh = target_obj.data

    # Store current values
    old_mirror_X=mesh.use_mirror_x
    old_mode=set_parent_armature_position(target_obj,"REST")
    old_key=target_obj.active_shape_key_index
    keys = target_obj.data.shape_keys.key_blocks

    # Go to edit mode and disable mirroring
    # (mirroring does not work properly with proportional edit)
    bpy.ops.object.mode_set(mode="EDIT")
    mesh.use_mirror_x=False

    # Select body part
    select_bodypart(target_obj,vertex_group_name)
    
    # Get proper position of selected block
    target_obj.active_shape_key_index=keys.find("Basis")
    proper_location=get_edit_selection_center()

    # Activate target shapekey and apply proportional move
    target_obj.active_shape_key_index=keys.find(target_shapekey.name)
    move_selection_vertices_to_proportional(proper_location,size=size)

    # Restore everything as we found it.
    bpy.ops.object.mode_set(mode="OBJECT")
    set_parent_armature_position(target_obj,old_mode)
    target_obj.active_shape_key_index=old_key
    mesh.use_mirror_x=old_mirror_X
    

def get_lr_numbered_bones(
    armature: bpy.types.Object,
    *,
    case_sensitive: bool = False,
    include_edit_bones: bool = False,
) -> list[str]:

    if armature is None or armature.type != 'ARMATURE':
        raise ValueError("armature must be an armature object")

    if include_edit_bones and armature.mode == 'EDIT':
        bones = armature.data.edit_bones
    else:
        bones = armature.data.bones

    if case_sensitive:
        pattern = re.compile(r'^[LR].*\d$')
    else:
        pattern = re.compile(r'^[LRlr].*\d$')

    return [b.name for b in bones if pattern.match(b.name)]
    
def shapekeys_fix_limb_positions(mesh_obj,active_shape_key):
    
    if not active_shape_key:
        return
    
    vertex_groups=[("selector_pelvis",.25),
                   ("selector_left_elbow",.2),("selector_right_elbow",.2),
                   ("selector_left_hand",.25),("selector_right_hand",.25),
                   ("selector_left_knee",.3),("selector_right_knee",.3),
    ]
    
    for vg,radius in vertex_groups:
        move_selected_to_target(mesh_obj,vertex_group_name=vg,target_shapekey=active_shape_key,size=radius)

def shapekeys_fix_fingerts_toes(mesh_obj,target_shapekey):

    fingers_toes=get_lr_numbered_bones(mesh_obj.parent)

    for vg in fingers_toes:
        move_selected_to_target(mesh_obj,vertex_group_name=vg,target_shapekey=target_shapekey,size=0.01)

def shapekeys_fix_Face(mesh_obj,target_shapekey):
    face=["selector_forehead","selector_right_eye","selector_left_eye"]
    for vg in face:
        move_selected_to_target(mesh_obj,vertex_group_name=vg,target_shapekey=target_shapekey,size=0.03)
          