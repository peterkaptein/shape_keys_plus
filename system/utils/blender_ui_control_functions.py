import re

import bpy

from ...DAZ_helpers.utils.selected_object_functions import *
from .blender_environment_functions import *
from .blender_object_checks_functions import can_move


def create_panel(layout,panel_id,panel_name,icon=None, default_closed=True):
    header, panel = layout.panel(panel_id, default_closed=default_closed)

    if icon:
        header.label(text=panel_name,icon=icon)
    else:
        header.label(text=panel_name)
    return panel

def draw_blender_controls(layout, context):
    """
    Renders switches and selectors for:
    - Object mode
    - Sculpt/Edit mode mirror X
    - Viewport object color (Object/Texture)
    - Viewport X-Ray toggle
    """
    obj = context.active_object
    view = get_view3d_shadingspace()
    
    # --- Mode Switching ---


    current_mode = bpy.context.mode
    mode_name="Object mode"
    if current_mode=="EDIT_MESH":
        mode_name="Edit mode"
    if current_mode=="SCULPT":
        mode_name="Sculpt mode"


    box = layout.box()
    row = box.row(align=True)
    row.label(text="Go to mode:")
    if current_mode!="OBJECT": row.operator("object.mode_set", text="Object").mode = 'OBJECT'
    if obj and obj.type == 'MESH':
        if current_mode!="EDIT_MESH":row.operator("object.mode_set", text="Edit").mode = 'EDIT'
        if current_mode!="SCULPT":row.operator("object.mode_set", text="Sculpt").mode = 'SCULPT'

    box.label(text=f"In {mode_name}:")
    box.prop(view.shading, "show_xray", text="Enable X-Ray")
    
    # --- Mirror X (Sculpt/Edit mode) ---
    if obj and obj.type == 'MESH' and context.mode in {'EDIT_MESH', 'SCULPT'}:
        box.prop(obj.data, "use_mirror_x", text="Mirror X")
    
    # --- Viewport Object Color (Object/Texture) ---
    if view and view.type == 'VIEW_3D' and current_mode=="OBJECT":
        row = box.row(align=True)
        row.use_property_split = False
        row.label(text="Obj color")
        row.prop_enum(view.shading, "color_type", 'OBJECT', text="Object")
        row.prop_enum(view.shading, "color_type", 'TEXTURE', text="Texture")

    if view and view.type == 'VIEW_3D' and current_mode!="EDIT_MESH":
        draw_pose_rest_switch(box, get_armature())
    

def draw_pose_rest_switch(layout, armature_obj):
    """
    Renders a switch to toggle an armature between Pose and Rest position.
    
    :param layout: The UILayout container (e.g., self.layout in a panel).
    :param armature_obj: The armature object.
    """
    if not armature_obj or armature_obj.type != 'ARMATURE':
        layout.label(text="Select an armature", icon='ERROR')
        return


    # pose_position is an enum: 'POSE' or 'REST'
    row = layout.row(align=True)
    row.use_property_split = False
    row.label(text="Armature")
    row.prop_enum(armature_obj.data, "pose_position", 'POSE', text="Pose")
    row.prop_enum(armature_obj.data, "pose_position", 'REST', text="Rest")




def set_transform_tool(tool_name):
    """
    Set the active tool in the 3D Viewport.
    Valid tool_name values include 'builtin.move', 'builtin.rotate', 'builtin.scale'.
    """
    # Ensure the context is correct (e.g., a 3D Viewport area is active)
    if bpy.context.area and bpy.context.area.type == "VIEW_3D":
        bpy.ops.wm.tool_set_by_id(name=tool_name)
    else:
        print("Active area is not a 3D Viewport.")



def draw_rotation_sliders(
    layout, target_obj, rotation_prop="rotation_euler", text_prefix="Rotation"
):
    """
    Draws X, Y, Z rotation sliders for a target (Object or PoseBone).
    If a LIMIT_ROTATION constraint exists, uses its min/max for the slider bounds.

    :param layout: The UILayout container (e.g., self.layout in a panel).
    :param target: bpy.types.Object or bpy.types.PoseBone with rotation properties.
    :param rotation_prop: "rotation_euler" for objects/bones, or "rotation_quaternion" if needed.
    :param text_prefix: Label prefix for each axis.
    """

    if not target_obj:
        return

    if can_move(target_obj):
        return

    col = layout.column(align=True)
    if not target_obj or not target_obj.name.startswith("IK_"):
        return

    # --- 1. Try to find a LIMIT_ROTATION constraint on the target ---
    limit_constraint = None
    if hasattr(target_obj, "constraints"):
        for c in target_obj.constraints:
            if c.type == "LIMIT_ROTATION":
                limit_constraint = c
                break

    # --- 2. Determine min/max for each axis ---
    # Default to a sensible range if no constraint is found
    bounds = {
        "x": (-3.14159, 3.14159),  # -180 to 180 degrees in radians
        "y": (-3.14159, 3.14159),
        "z": (-3.14159, 3.14159),
    }

    if limit_constraint:
        # Blender stores Limit Rotation values in RADIANS.
        # The constraint properties are min_x, max_x, etc. [citation:3]
        if limit_constraint.use_limit_x:
            bounds["x"] = (limit_constraint.min_x, limit_constraint.max_x)
        if limit_constraint.use_limit_y:
            bounds["y"] = (limit_constraint.min_y, limit_constraint.max_y)
        if limit_constraint.use_limit_z:
            bounds["z"] = (limit_constraint.min_z, limit_constraint.max_z)

    list_name = target_obj.name.split(".")[1]

    col.label(text=list_name, icon="ORIENTATION_GIMBAL")

    # --- 3. Draw three sliders with the computed bounds ---
    # layout.prop with index selects a single component of a vector property.
    # slider=True makes it a bar instead of a number field.
    # min/max are provided so Blender does not use a huge default range. [citation:10]
    for axis, idx in (("x", 0), ("y", 1), ("z", 2)):
        if not is_locked(axis, target_obj):
            mn, mx = bounds[axis]
            prop = col.prop(
                target_obj,
                rotation_prop,
                index=idx,
                text=f"{text_prefix} {axis.upper()}",
                slider=False,
            )



def on_depsgraph_update(scene, depsgraph):
    for update in depsgraph.updates:
        if update.is_updated_transform:
            obj = update.id
            if isinstance(obj, bpy.types.Object):
                print(f"Object moved: {obj.name}")


def register_drag_drop_handler():
    bpy.app.handlers.depsgraph_update_post.append(on_depsgraph_update)



def draw_sentences_to_multiline(text,layout=None, wrap_width=None):

    if not text:
        return ""

    # Split on sentence terminators (. ! ?) followed by whitespace or end.
    # Keeps the terminator with the sentence, ignores decimals like "3.14".
    parts = re.split(r'(?<=[.!?])\s+', text.strip())

    lines=[p for p in parts if p]

    if wrap_width:
        lines = []
        for sentence in parts:
            if not sentence:
                continue
            lines.extend(_wrap_sentence(sentence, wrap_width))

    if layout:
        for line in lines:
            layout.label(text=line)

    return lines


def _wrap_sentence(sentence, width):
    """Word-wrap a single sentence to `width` characters per line."""
    words = sentence.split(" ")
    if not words:
        return [sentence]

    lines = []
    current = words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) <= width:
            current += " " + word
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines