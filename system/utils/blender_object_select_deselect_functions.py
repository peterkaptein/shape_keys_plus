import bpy

def deselect_all_objects():
    """Deselect all objects in the current scene."""
    for obj in bpy.context.scene.objects:
        obj.select_set(False)
    # Clear the active object as well, so nothing is "highlighted"
    bpy.context.view_layer.objects.active = None


def select_objects(objects):
    """
    Select an array of objects.
    :param objects: List or tuple of Blender objects to select.
    The last object in the list becomes the active object.
    """
    # First make sure nothing else is selected
    deselect_all_objects()

    if not objects:
        return

    for obj in objects:
        obj.select_set(True)

    # Set the last object as active (required by many operators like join, merge rigs, etc.)
    bpy.context.view_layer.objects.active = objects[-1]

