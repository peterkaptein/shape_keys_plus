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
