import bpy
from bpy.app.handlers import persistent

from ...system.utils.blender_object_checks_functions import can_move
from ...system.utils.blender_ui_control_functions import (
    create_panel,
    draw_rotation_sliders,
)
from ...system.utils.ik_functions import force_blender_to_update_IK_after_each_keyframe
from ...utils.class_registration_functions import register_class, unregister_class
from ..blender_collections.list_object_collections import *
from ..filesystem.file_browser_classes import DAZ_POSE_BROWSER
from ..utils.checks_functions import has_property
from ..utils.ik_control_snap_functions import snap_all_ik_children_to_fk
from ..utils.selected_object_functions import (
    get_selected_mesh,
    scene_has_my_target_mesh,
)
from .ik_control_list_functions import (
    on_IK_index_update,
    update_IK_list,
)
from .pose_mode_functions import (
    is_IK_mode,
    set_armature_pose_mode,
    switch_to_FK_mode,
    switch_to_IK_mode,
)

IK_active_object = None

active_object = None


# ------------------------------------------------------------------------
# UI
# ------------------------------------------------------------------------
class ArmatureIK_FKPanel(bpy.types.Panel):
    bl_label = "Posing"
    bl_idname = "DAZ_PT_PoseHelper"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Character Workflow"

    active_object = None

    def draw_header(self, context):
        # This draws the icon in the header
        self.layout.label(text="", icon="CON_ARMATURE")

    @classmethod
    def poll(cls, context):
        obj = get_selected_mesh()

        return True  # obj and (is_armature(obj) or is_armature(obj.parent))

    def draw(self, context):
        global active_object

        layout = self.layout
        layout.use_property_split = True

        if not scene_has_my_target_mesh():
            layout.label(
                text="Select Target/source mesh in 'Main settings'", icon="ERROR"
            )
            return

        target_object = get_selected_mesh()

        if active_object != target_object:
            update_IK_list(context)
            active_object = target_object

        # layout.label(text=target_object.name, icon='PROP_CON')
        if has_property(target_object, "JCM_val_ArmThickness") and (panel := create_panel(
                layout,
                panel_id="djiooooidio",
                panel_name=target_object.name,
                icon="PROP_CON",
            )):
                panel.label(text="Shape key JCM settings")
                panel.prop(
                    data=target_object,
                    property='["JCM_val_ArmThickness"]',
                    text="Arm thickness",
                )
                panel.prop(
                    data=target_object,
                    property='["JCM_val_LegThickness"]',
                    text="Leg thickness",
                )

        if panel := create_panel(
            layout,
            panel_id="dji00oj-joidio",
            panel_name="DAZ poses",
            icon="ARMATURE_DATA",
        ):
            DAZ_POSE_BROWSER.draw_filebrowser(context,layout)

        if panel := create_panel(
            layout,
            panel_id="djiojjoidio",
            panel_name=target_object.parent.name,
            icon="ARMATURE_DATA",
        ):
            # ---------------------------
            # SHAPEKEY BOX
            # ---------------------------
            IK_mode = is_IK_mode(target_object)
            label = "Switch to IK posing"
            description = "Allows you to drag the FK objects to adust the pose."
            icon = "VIEW_PAN"
            if IK_mode:
                label = "Switch to manual posing"
                description = "Bakes the FK pose and switches to manual posing"
                icon = "BONE_DATA"

            panel.operator("object.switch_to_ik_mode", text=label, icon=icon)
            panel.operator("object.snap_ik_to_fk")

            wm = context.window_manager
            draw_collenction_tree(context, layout)
            # row = panel.row()
            # row.template_list(
            #     "IK_UL_IK_controls_list", "IK_UL_IK_controls_list",
            #     wm, "IK_items",
            #     wm, "IK_index",
            #     rows=6,
            # )

            draw_rotation_sliders(panel, target_obj=bpy.context.object)


class SwitchToFKIKModeOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.switch_to_ik_mode"
    bl_label = "Switch to manual posing"
    bl_description = "Bakes the FK pose and switches to manual posing"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):

        return True

    def execute(self, context):
        target_object = get_selected_mesh()

        IK_mode = is_IK_mode(target_object)

        if IK_mode:
            # snap_all_ik_children_to_fk(target_object.parent)
            switch_to_FK_mode(target_object.parent)
            set_armature_pose_mode(target_object.parent)

        else:
            snap_all_ik_children_to_fk(target_object.parent)
            switch_to_IK_mode(target_object.parent)

        return {"FINISHED"}


class SnapIKToFKOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.snap_ik_to_fk"
    bl_label = "Snap IK controls to FK"
    bl_description = "Bakes the FK pose and switches to manual posing"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(self, context):
        target_object = get_selected_mesh()

        if not target_object.parent:  # noqa: SIM103
            return False

        return True

    def execute(self, context):
        target_object = get_selected_mesh()

        snap_all_ik_children_to_fk(target_object.parent)

        return {"FINISHED"}


class StartAutoIKRecalcOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.auto_ik_recalc"
    bl_label = "Start auto IK recalc"
    bl_description = "Will force blender every 2 seconds to recalculate IK, so that frames.."
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(self, context):
        target_object = get_selected_mesh()

        if not target_object.parent:  # noqa: SIM103
            return False

        return True

    def execute(self, context):
        target_object = get_selected_mesh()

        snap_all_ik_children_to_fk(target_object.parent)

        return {"FINISHED"}
force_blender_to_update_IK_after_each_keyframe()

class IK_ListItem(bpy.types.PropertyGroup):
    name: bpy.props.StringProperty() # type: ignore


class IK_UL_IK_controls_list(bpy.types.UIList):
    bl_idname = "IK_UL_IK_controls_list"

    def draw_item(
        self,
        context,
        layout,
        data,
        item,
        icon,
        active_data,
        active_propname,
        index,
        flt_flag,
    ):

        obj = bpy.data.objects.get(item.name)

        if obj:
            list_name = item.name.split(".")[1]
            if can_move(obj):
                layout.label(text=list_name, icon="ORIENTATION_LOCAL")
            else:
                layout.label(text=list_name, icon="ORIENTATION_GIMBAL")
        else:
            layout.label(text=item.name)


class IK_OT_select_object(bpy.types.Operator):
    bl_idname = "fk.select_object"
    bl_label = "Select FK Object"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    object_name: bpy.props.StringProperty() # type: ignore

    def execute(self, context):
        obj = bpy.data.objects.get(self.object_name)
        if not obj:
            self.report({"WARNING"}, f"Object '{self.object_name}' not found")
            return {"CANCELLED"}

        # Deselect all, then select the target and make it active
        for o in context.view_layer.objects:
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {"FINISHED"}


class IK_OT_refresh_list(bpy.types.Operator):
    bl_idname = "fk.refresh_list"
    bl_label = "Refresh FK List"

    def execute(self, context):
        print("Refresh FK list")
        update_IK_list(context)
        return {"FINISHED"}

# ------------------------------------------------------------------------
# Register / Unregister
# ------------------------------------------------------------------------
classes = (
    ArmatureIK_FKPanel,
    SwitchToFKIKModeOperator,
    SnapIKToFKOperator,
    IK_OT_refresh_list,
    IK_OT_select_object,
    IK_ListItem,
    IK_UL_IK_controls_list,
)


def register_armature_ik_panel():
    for cls in classes:
        register_class(cls)

    bpy.types.WindowManager.IK_items = bpy.props.CollectionProperty(type=IK_ListItem)
    bpy.types.WindowManager.IK_index = bpy.props.IntProperty(update=on_IK_index_update)
    bpy.types.WindowManager.active_object_name = bpy.props.StringProperty()

    # bpy.types.Object.my_tools = PointerProperty(type=MyCustomToolsSettings)
    # bpy.types.Mesh.my_tools = PointerProperty(type=MyCustomToolsSettings)
    bpy.types.Armature.CWF_show_armature = BoolProperty(default=False)
    bpy.types.Armature.CWF_use_IK = BoolProperty(default=False)

    bpy.types.Armature.CWF_has_body_bones = BoolProperty(default=True)
    bpy.types.Armature.CWF_has_penis_bones = BoolProperty(default=False)
    bpy.types.Armature.CWF_has_pussy_bones = BoolProperty(default=False)
    bpy.types.Armature.CWF_has_tail_bones = BoolProperty(default=False)
    bpy.types.Armature.CWF_has_face_bones = BoolProperty(default=False)

    # IK is contstantly lagging one step behind, This will trigger a forced update after ev
    force_blender_to_update_IK_after_each_keyframe()



def unregister_armature_ik_panel():
    for cls in classes:
        unregister_class(cls)

    del bpy.types.WindowManager.IK_items
    del bpy.types.WindowManager.IK_index
    del bpy.types.WindowManager.active_object_name
