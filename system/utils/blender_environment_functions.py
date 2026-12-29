import bpy
from mathutils import Vector


def get_view3d_shadingspace():
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            return space
    return None


def refresh_context_region_ui(context):
    context.region.tag_redraw()


def show_spinning_cursor():
    bpy.context.window.cursor_set("WAIT")

    # Stop running timer, if there
    if bpy.app.timers.is_registered(show_default_cursor):
        bpy.app.timers.unregister(show_default_cursor)

    # Automatically switch off spinner after 1 minute, in case code bombs
    bpy.app.timers.register(show_default_cursor, first_interval=60)


def show_default_cursor():
    bpy.context.window.cursor_set("DEFAULT")


def move_and_keyframe(obj, location, always_set_keyframe=True, frame=None):
    if frame is not None:
        bpy.context.scene.frame_set(frame)  # <-- skipped

    if set_location_if_changed(obj, location) or always_set_keyframe:
        obj.keyframe_insert(
            data_path="location", frame=frame
        )  # <-- keys at frame_current


def keyframe_object_location(obj):
    obj.keyframe_insert(
            data_path="location"
        )  

def set_location_if_changed(obj, location, eps=1e-6):
    """Set obj.location, return True if it actually changed."""
    new = Vector(location)
    old = obj.location.copy()

    if (new - old).length <= eps:
        return False

    obj.location = new
    return True


import bpy


def show_bone_constraints_panel(armature_obj=None, bone_name=None):
    """
    Switch the Properties editor to the Bone Constraints tab.

    The Bone Constraints tab is only valid when:
      - The active object is an ARMATURE
      - We're in POSE mode
      - A bone is active (armature.data.bones.active is set)

    Args:
        armature_obj: Armature object (optional — uses active object if None)
        bone_name:    Bone to make active (optional — keeps current active bone)

    Returns:
        True if the context switch was applied, False otherwise.
    """
    # --- Resolve armature ---
    if armature_obj is None:
        armature_obj = bpy.context.active_object
    if armature_obj is None or armature_obj.type != 'ARMATURE':
        return False

    # --- Ensure the armature is the active object ---
    if bpy.context.view_layer.objects.active != armature_obj:
        bpy.context.view_layer.objects.active = armature_obj

    # --- Ensure Pose Mode ---
    if bpy.context.mode != 'POSE':
        try:
            bpy.ops.object.mode_set(mode='POSE')
        except RuntimeError:
            return False

    # --- Ensure a bone is active (Bone Constraints tab needs one) ---
    if bone_name is not None:
        bone = armature_obj.data.bones.get(bone_name)
        if bone is None:
            return False
        armature_obj.data.bones.active = bone

    if armature_obj.data.bones.active is None:
        # No active bone — pick the first one so the tab can show
        if len(armature_obj.data.bones) == 0:
            return False
        armature_obj.data.bones.active = armature_obj.data.bones[0]

    # --- Find the Properties editor and switch its context ---
    if bpy.context.screen is None:
        return False  # background mode

    switched = False
    for area in bpy.context.screen.areas:
        if area.type != 'PROPERTIES':
            continue
        space = area.spaces.active
        try:
            space.context = 'BONE_CONSTRAINT'
            switched = True
        except (TypeError, AttributeError):
            # Some builds expose it under a different name; try fallbacks
            for ctx in ('BONE_CONSTRAINT', 'CONSTRAINT', 'BONE'):
                try:
                    space.context = ctx
                    switched = True
                    break
                except (TypeError, AttributeError):
                    continue
        area.tag_redraw()

    return switched