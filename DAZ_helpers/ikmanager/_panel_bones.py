from dataclasses import *

import bpy  # type: ignore

from ..ikgenerator.ik_constraint_functions import (
    copy_bone_constraints_to_IK_constraints,
    copy_IK_constraints_to_bone_constraints,
)
from ..posing._panel_armature_IK import *
from ..utils.selected_object_functions import get_armature
from .ikmanager_data import build_bone_list, update_bone_list_index


# ----------------------------------------------------------------------
# 1. PropertyGroup to hold bone names for the UIList
# ----------------------------------------------------------------------
class BoneListItem(bpy.types.PropertyGroup):
    name: bpy.props.StringProperty()  # type: ignore
    depth: bpy.props.IntProperty()  # type: ignore


# ----------------------------------------------------------------------
# 2. UIList that shows the bone name and a CON_KINEMATIC icon if an IK
#    constraint exists on that bone.
# ----------------------------------------------------------------------
class BONE_UL_list(bpy.types.UIList):
    bl_idname = "BONE_UL_list"

    def draw_item(
        self, context, layout, data, item, icon, active_data, active_propname, index
    ):
        # 'item' is a BoneListItem with .name

        bone_name = item.name
        depth = item.depth
        arm = get_armature()

        if not arm:
            return

        pose_bone = arm.pose.bones.get(bone_name) if arm else None

        spaces = str(depth)
        for _ in range(depth):
            spaces = spaces + " "

        if pose_bone:
            # Check for an IK constraint
            has_ik = any(c.type == "IK" for c in pose_bone.constraints)
            row = layout.row(align=False)

            for _ in range(depth):
                # Use the customizable folder indentation.
                row.separator(factor=1)

            # indent_col, content_col = row.split(factor=min(depth * 0.01, 0.5))

            if has_ik:
                row.label(text=bone_name, icon="CON_KINEMATIC")
            else:
                row.label(text=bone_name, icon="BONE_DATA")
        else:
            layout.label(text=bone_name + " (missing)", icon="ERROR")


# ----------------------------------------------------------------------
# 4. Operator: Copy rotation limits from the Limit Rotation constraint
#    to the IK constraint's lock_rotation values.
# ----------------------------------------------------------------------
class BONE_OT_copy_rotation_limits(bpy.types.Operator):
    bl_idname = "bone.copy_rotation_limits"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012
    bl_label = "Copy rotation limits from constraints"
    bl_description = ""

    def execute(self, context):
        armature = get_armature()
        if not armature or armature.type != "ARMATURE":
            self.report({"ERROR"}, "No active armature")
            return {"CANCELLED"}

        bone_name = context.scene.bone_list[context.scene.bone_list_index].name

        copy_bone_constraints_to_IK_constraints(armature, bone_name)
        self.report({"INFO"}, "Rotation limits copied to IK constraint")
        return {"FINISHED"}


class BONE_OT_copy_to_rotation_limits(bpy.types.Operator):
    bl_idname = "bone.copy_to_rotation_limits"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012
    bl_label = "Copy rotation limits to constraints"
    bl_description = ""

    def execute(self, context):
        armature = get_armature()
        if not armature or armature.type != "ARMATURE":
            self.report({"ERROR"}, "No active armature")
            return {"CANCELLED"}

        bone_name = context.scene.bone_list[context.scene.bone_list_index].name

        copy_IK_constraints_to_bone_constraints(armature, bone_name)

        self.report({"INFO"}, "Rotation limits copied to IK constraint")
        return {"FINISHED"}


# ----------------------------------------------------------------------
# 5. Operator: Create an IK constraint on the selected bone if none exists.
# ----------------------------------------------------------------------
class BONE_OT_create_ik(bpy.types.Operator):
    bl_idname = "bone.create_ik"
    bl_label = "Create IK"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    def execute(self, context):
        arm = get_armature()
        if not arm or arm.type != "ARMATURE":
            self.report({"ERROR"}, "No active armature")
            return {"CANCELLED"}

        bone_name = context.scene.bone_list[context.scene.bone_list_index].name
        pose_bone = arm.pose.bones.get(bone_name)
        if not pose_bone:
            self.report({"ERROR"}, "Bone not found")
            return {"CANCELLED"}

        # Check if an IK constraint already exists
        if any(c.type == "IK" for c in pose_bone.constraints):
            self.report({"WARNING"}, "Bone already has an IK constraint")
            return {"CANCELLED"}

        ik = pose_bone.constraints.new("IK")
        ik.name = "IK"
        # Optionally set sensible defaults
        ik.chain_count = 2
        ik.use_tail = True

        self.report({"INFO"}, f"IK constraint created on '{bone_name}'")
        return {"FINISHED"}

def _sync_index(a, b):
    # remor
    return
    

# ----------------------------------------------------------------------
# 7. The Panel
# ----------------------------------------------------------------------
class BONE_PT_ik_panel(bpy.types.Panel):
    bl_label = "Bone Constraints"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Character Workflow"

    def draw_header(self, context):
        # This draws the icon in the header
        self.layout.label(text="", icon="CONSTRAINT_BONE")

    def draw(self, context):
        layout = self.layout.box()
        layout.use_property_split = True

        scene = context.scene
        arm = get_armature()

        if not arm or arm.type != "ARMATURE":
            layout.label(text="Select an armature", icon="ERROR")
            return

        layout.label(text=arm.name, icon="ARMATURE_DATA")
        box = layout.box()
        box.prop(
            arm.pose,
            "ik_solver",
            text="IK solver",
        )

        active_bone = arm.data.bones.active
        if active_bone:
            for i, item in enumerate(scene.bone_list):
                if item.name == active_bone.name:
                    if scene.bone_list_index != i:
                        # Defer to timer so we can set vale
                        bpy.app.timers.register(
                            lambda s=scene, idx=i: _sync_index(s, idx),
                            first_interval=0.0,
                        )
                    break

        if panel := create_panel(
            layout, "my_unique_panel_n", "Bones", default_closed=True,
            icon="BONE_DATA",
        ):
            # Refresh button to rebuild the list
            panel.operator(
                "bone.build_list", text="Refresh Bone List", icon="FILE_REFRESH"
            )

            # The UIList
            row = panel.row()
            row.template_list(
                "BONE_UL_list",
                "BONE_UL_list",
                scene,
                "bone_list",
                scene,
                "bone_list_index",
                rows=6,
            )

        # Selected bone details
        if scene.bone_list_index >= 0 and scene.bone_list_index < len(scene.bone_list):
            bone_name = scene.bone_list[scene.bone_list_index].name
            pose_bone = arm.pose.bones.get(bone_name)
            if not pose_bone:
                layout.label(text="Bone not found in armature", icon="ERROR")
                return

            layout.separator()
            layout.label(text=f"Selected: {bone_name}", icon="BONE_DATA")

            # Sync temporary properties from the actual data when the selection changes.
            # (In a real addon you'd use an update callback on bone_list_index; here we
            #  fill them each time the panel is drawn, so the user always sees current values.)
            ik_con = next((c for c in pose_bone.constraints if c.type == "IK"), None)
            lim_con = next(
                (c for c in pose_bone.constraints if c.type == "LIMIT_ROTATION"), None
            )

            if panel := create_panel(
                layout, "my_unique_panel_a", "IK Constraints", default_closed=True
            ):
                draw_IK_constraints(ik_con, panel)
            if panel := create_panel(
                layout,
                "my_unique_panel_b",
                "Bone rotation constraints",
                default_closed=True,
            ):
                draw_IK_bone_constrainst(panel, pose_bone, lim_con)
            if panel := create_panel(
                layout,
                "my_unique_panel_c",
                "Rotation limit constraints",
                default_closed=True,
            ):
                draw_limit_constraints(lim_con, panel)


def draw_IK_bone_constrainst(layout, pose_bone, lim_con):
    box = layout.box()
    # --- Bone's own IK stiffness values ---
    # box = layout.box()
    box.label(text="Bone Inverse Kinematics", icon="BONE_DATA")

    box.label(text="Lock Rotation:")
    row = box.row(align=True)
    row.prop(pose_bone, "lock_ik_x", text="X")
    row.prop(pose_bone, "lock_ik_y", text="Y")
    row.prop(pose_bone, "lock_ik_z", text="Z")

    row = box.row(align=True)
    row.label(text="Rotation limits/stifness:")

    if lim_con:
        row = row.row(align=True)
        row.operator("bone.copy_rotation_limits", text="", icon="COPYDOWN")
        row.operator("bone.copy_to_rotation_limits", text="", icon="PASTEDOWN")

    if not pose_bone.lock_ik_x:
        row = box.row(align=True)
        col = row.column(align=True)
        col.prop(pose_bone, "use_ik_limit_x", text="X")
        col = row.column(align=True)
        col.prop(pose_bone, "ik_min_x", text="Min")
        col.prop(pose_bone, "ik_max_x", text="Max")
        col.prop(pose_bone, "ik_stiffness_x", text="X stiffness")
        col.separator()

    if not pose_bone.lock_ik_y:
        row = box.row(align=True)
        col = row.column(align=True)
        col.prop(pose_bone, "use_ik_limit_y", text="Y")
        col = row.column(align=True)
        col.prop(pose_bone, "ik_min_y", text="Min")
        col.prop(pose_bone, "ik_max_y", text="Max")
        col.prop(pose_bone, "ik_stiffness_y", text="Y stiffness")
        col.separator()

    if not pose_bone.lock_ik_z:
        row = box.row(align=True)
        row.enabled = not pose_bone.lock_ik_z
        col = row.column(align=True)
        col.prop(pose_bone, "use_ik_limit_z", text="Z")
        col = row.column(align=True)
        col.prop(pose_bone, "ik_min_z", text="Min")
        col.prop(pose_bone, "ik_max_z", text="Max")
        col.prop(pose_bone, "ik_stiffness_z", text="Z stiffness")
        col.separator()


def draw_IK_constraints(ik_con, layout):
    # --- IK Constraint Values ---
    if ik_con:
        box = layout.box()
        box.label(text="IK Constraint", icon="CON_KINEMATIC")

        col = box.column(align=True)
        col.prop(ik_con, "influence", text="Influence")
        col.prop(ik_con, "chain_count", text="Chain Count")
        col.separator()
        col.separator()
        col.prop(ik_con, "target", text="Target")
        col.separator()
        col.prop(ik_con, "pole_target", text="Pole target")
        col.separator()
        col.prop(ik_con, "pole_angle", text="Pole Angle")
        col.separator()
        col.prop(ik_con, "iterations", text="Iterations")
        col.separator()
        col.prop(ik_con, "use_stretch", text="Use Stretch")
        col.prop(ik_con, "use_tail", text="Use Tail")

        row = box.row(align=True)
        row.prop(ik_con, "use_location", text="Use position")
        row.prop(ik_con, "weight", text="Weight")
        row = box.row(align=True)
        row.prop(ik_con, "use_rotation", text="Use rotation")
        row.prop(ik_con, "orient_weight", text="Weight")

        # Lock rotation checkboxes (editable)
        box.label(text="Lock Rotation:")
        row = box.row(align=True)

        row.prop(ik_con, "lock_rotation_x", text="X")
        row.prop(ik_con, "lock_rotation_y", text="Y")
        row.prop(ik_con, "lock_rotation_z", text="Z")

    else:
        layout.label(text="No IK constraint", icon="INFO")
        layout.operator("bone.create_ik", text="Create IK", icon="ADD")


def draw_limit_constraints(lim_con, layout):
    # --- Limit Rotation Constraint Values ---
    if lim_con:
        box = layout.box()
        box.label(text="Limit Rotation Constraint", icon="CON_ROTLIMIT")
        row = box.row(align=True)

        row = box.row(align=True)
        col = row.column(align=True)
        col.prop(lim_con, "use_limit_x", text="X")
        col = row.column(align=True)
        col.prop(lim_con, "min_x", text="Min")
        col.prop(lim_con, "max_x", text="Max")
        col.separator()

        row = box.row(align=True)
        col = row.column(align=True)

        col.prop(lim_con, "use_limit_y", text="Y")
        col = row.column(align=True)
        col.prop(lim_con, "min_y", text="Min")
        col.prop(lim_con, "max_y", text="Max")
        col.separator()
        row = box.row(align=True)
        col = row.column(align=True)
        col.prop(lim_con, "use_limit_z", text="Z")
        col = row.column(align=True)
        col.prop(lim_con, "min_z", text="Min")
        col.prop(lim_con, "max_z", text="Max")

        if lim_con:
            box.operator(
                "bone.copy_rotation_limits",
                text="Copy Rotation Limits to bone",
                icon="COPYDOWN",
            )

    else:
        layout.label(text="No Limit Rotation constraint", icon="INFO")


# ----------------------------------------------------------------------
# 8. Small operator to trigger the list rebuild (used by the Refresh button)
# ----------------------------------------------------------------------
class BONE_OT_build_list(bpy.types.Operator):
    bl_idname = "bone.build_list"
    bl_label = "Build Bone List"

    def execute(self, context):
        build_bone_list(get_armature())
        return {"FINISHED"}


# ----------------------------------------------------------------------
# 9. Registration
# ----------------------------------------------------------------------
classes = (
    BoneListItem,
    BONE_UL_list,
    BONE_OT_copy_rotation_limits,
    BONE_OT_copy_to_rotation_limits,
    BONE_OT_create_ik,
    BONE_OT_build_list,
    BONE_PT_ik_panel,
)


def register_bones_panel():
    for cls in classes:
        register_class(cls)

    bpy.types.Scene.bone_list = bpy.props.CollectionProperty(type=BoneListItem)
    bpy.types.Scene.bone_list_index = bpy.props.IntProperty(
        update=update_bone_list_index
    )


def unregister_bones_panel():
    for cls in reversed(classes):
        unregister_class(cls)

    del bpy.types.Scene.bone_list
    del bpy.types.Scene.bone_list_index
