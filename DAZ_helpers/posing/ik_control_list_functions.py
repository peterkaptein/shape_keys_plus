
from ...system.utils.blender_object_checks_functions import can_move  # noqa: I001
from ...system.utils.blender_ui_control_functions import set_transform_tool
from ..utils.selected_object_functions import get_selected_mesh, getGenesisMesh
import bpy # type: ignore

def update_IK_list(context):
    wm = context.window_manager
    armature_object = getGenesisMesh()

    wm.IK_items.clear()

    if not armature_object:
        print("update_IK_list: No active object found, Exit")
        return

    if (
        armature_object.type == "MESH"
        and armature_object.parent
        and armature_object.parent.type == "ARMATURE"
    ):
        armature_object = armature_object.parent
    else:
        print(armature_object.name, "is not an armature")
        return

    for item in get_IK_children(armature_object):
        list_item = wm.IK_items.add()

        if isinstance(item, str):
            list_item.name = item
        else:
            list_item.name = item.name

def on_IK_index_update(self, context):
    """Called when the active list index changes (i.e., a row is clicked)."""
    wm = context.window_manager
    target_object = get_selected_mesh()
    idx = wm.IK_index
    if 0 <= idx < len(wm.IK_items):
        if isinstance(wm.IK_items[idx], str):
            return

        obj = bpy.data.objects.get(wm.IK_items[idx].name)
        if obj:
            # Use the operator so selection goes through the proper context
            bpy.ops.fk.select_object(object_name=obj.name)

            if not can_move(obj):
                # Activate Rotate tool
                set_transform_tool("builtin.rotate")
            else:
                # Activate Move tool
                set_transform_tool("builtin.move")




#########################################################3
# LIST WITH IK CONTROL oBJCTS


def get_IK_children(armature_obj):
    """Return a list of child objects whose names start with 'IK_'."""
    if armature_obj is None or armature_obj.type != "ARMATURE":
        print(
            "NOR ARMATURE: armature_obj: ",
            (armature_obj and armature_obj.name) or "none",
        )
        return []
    Arms = [
        c
        for c in armature_obj.children
        if c.name.startswith("IK_") and "Arms" in c.name
    ]
    Legs = [
        c
        for c in armature_obj.children
        if c.name.startswith("IK_") and "Legs" in c.name
    ]
    Torso = [
        c
        for c in armature_obj.children
        if c.name.startswith("IK_") and "Torso" in c.name
    ]
    Hands = [
        c
        for c in armature_obj.children
        if c.name.startswith("IK_") and "Hands" in c.name
    ]
    Feet = [
        c
        for c in armature_obj.children
        if c.name.startswith("IK_") and "Feet" in c.name
    ]
    Head = [
        c
        for c in armature_obj.children
        if c.name.startswith("IK_") and "Head" in c.name
    ]
    return (
        ["Head"]
        + Head
        + ["Torso"]
        + Torso
        + ["Arms"]
        + Arms
        + ["Legs"]
        + Legs
        + ["Hands"]
        + Hands
        + ["Feet"]
        + Feet
    )

    # print("update_IK_list: Done. Items:",len(wm.IK_items))
    # wm.IK_index = -1
