import bpy
from bpy.props import BoolProperty, CollectionProperty, IntProperty, StringProperty

from ...system.utils.blender_environment_functions import show_bone_constraints_panel
from ...system.utils.blender_ui_control_functions import draw_sentences_to_multiline
from ..utils.selected_object_functions import get_armature
from .issue_analyzer_functions import (
    find_dependency_cycles,
    find_dependency_warnings,
    trigger_and_capture_cycles,
)

# ---------------------------------------------------------------------------
# Data model stored on the Scene so the UI can read it
# ---------------------------------------------------------------------------
# We store SuspectItem as a PropertyGroup so the UIList can bind to it.
# (Your SuspectItem dataclass can be converted with `_suspect_to_pg` below.)


class SUSPECT_Item(bpy.types.PropertyGroup):
    bone_name: StringProperty()
    controller_name: StringProperty()
    conflict_bone_name: StringProperty()
    info: StringProperty()
    issue_type: StringProperty()
    detail: StringProperty()
    solution: StringProperty()
    icon: StringProperty()
    label: StringProperty()
    # Store involved items as a single string, newline-separated.
    # (Keeps the PropertyGroup simple; parsed in the UI.)
    involved_bones: StringProperty(default="")
    involved_objects: StringProperty(default="")


def _suspect_to_pg(suspect, pg):
    """Copy a SuspectItem dataclass into a SUSPECT_Item PropertyGroup."""
    pg.bone_name = suspect.bone_name
    pg.issue_type = suspect.issue_type
    pg.icon = suspect.icon
    pg.label = suspect.label
    pg.detail = suspect.detail
    pg.solution = suspect.solution
    pg.involved_bones = "\n".join(suspect.involved_bones)
    pg.involved_objects = "\n".join(suspect.involved_objects)
    pg.conflict_bone_name = suspect.conflict_bone_name
    pg.info = "\n".join(suspect.info)
    pg.controller_name = "\n".join(suspect.controller_name)


# ---------------------------------------------------------------------------
# Selection / context switching helpers
# ---------------------------------------------------------------------------


def _find_armature_by_bone_name(bone_name, fallback_obj=None):
    """Find an armature object containing a bone with the given name."""
    if fallback_obj and fallback_obj.type == "ARMATURE":
        if bone_name in fallback_obj.data.bones:
            return fallback_obj
    for obj in bpy.data.objects:
        if obj.type == "ARMATURE" and bone_name in obj.data.bones:
            return obj
    return None


def _select_bone_and_pose(armature_obj, bone_name):
    """Switch to Pose Mode, select the bone, and make it active."""
    # Deselect everything
    bpy.ops.object.select_all(action="DESELECT")

    # Select the armature
    armature_obj.select_set(True)
    bpy.context.view_layer.objects.active = armature_obj

    # Enter Pose Mode
    if bpy.context.mode != "POSE":
        bpy.ops.object.mode_set(mode="POSE")

    # Select the bone in pose mode
    pb = armature_obj.pose.bones.get(bone_name)
    if pb:
        armature_obj.data.bones.active = armature_obj.data.bones[bone_name]

    # Force a redraw
    bpy.context.view_layer.update()


def _select_object_and_object_mode(obj):
    """Switch to Object Mode, select the object, make it active."""
    # Ensure we're in object mode first
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    # If the object is an armature, also try to show its data
    bpy.context.view_layer.update()


def _set_properties_constraints_context():
    """
    Try to switch the Properties editor to show the Constraints tab.
    This depends on the area being available in the current screen.
    """
    # Find a Properties editor in the current screen
    for area in bpy.context.screen.areas:
        if area.type == "PROPERTIES":
            # The constraints tab is available on object and bone properties.
            # The exact tab depends on context; we can set space context to
            # 'CONSTRAINT' when possible.
            space = area.spaces.active
            if space.type == "PROPERTIES":
                try:
                    space.context = "CONSTRAINT"
                except Exception:
                    # Fallback: try 'OBJECT'
                    try:
                        space.context = "OBJECT"
                    except Exception:
                        pass
            area.tag_redraw()


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------


class SUSPECT_OT_select_bone(bpy.types.Operator):
    """Switch to Pose Mode and select the involved bone"""

    bl_idname = "suspect.select_bone"
    bl_label = "Select Bone"
    bl_options = {"REGISTER"}

    bone_name: StringProperty()
    armature_name: StringProperty()

    def execute(self, context):
        arm = bpy.data.objects.get(self.armature_name)
        if arm is None:
            arm = _find_armature_by_bone_name(self.bone_name)
        if arm is None:
            self.report({"ERROR"}, f"Armature for bone '{self.bone_name}' not found")
            return {"CANCELLED"}

        _select_bone_and_pose(arm, self.bone_name)
        _set_properties_constraints_context()
        self.report({"INFO"}, f"Selected bone '{self.bone_name}' in Pose Mode")
        show_bone_constraints_panel()

        return {"FINISHED"}


class SUSPECT_OT_select_object(bpy.types.Operator):
    """Switch to Object Mode and select the involved object"""

    bl_idname = "suspect.select_object"
    bl_label = "Select Object"
    bl_options = {"REGISTER"}

    object_name: StringProperty()

    def execute(self, context):
        obj = bpy.data.objects.get(self.object_name)
        if obj is None:
            self.report({"ERROR"}, f"Object '{self.object_name}' not found")
            return {"CANCELLED"}

        _select_object_and_object_mode(obj)
        _set_properties_constraints_context()
        self.report({"INFO"}, f"Selected object '{self.object_name}'")
        return {"FINISHED"}


class SUSPECT_OT_refresh(bpy.types.Operator):
    """Re-run the dependency cycle check on the active armature"""

    bl_idname = "suspect.refresh"
    bl_label = "Refresh Suspects"
    bl_options = {"REGISTER"}

    def execute(self, context):
        if not find_suspects(self, context):
            return {"CANCELLED"}

        return {"FINISHED"}


def find_suspects(self, context):
    arm = get_armature()

    if arm is None or arm.type != "ARMATURE":
        # Try to find an armature in the scene
        return False
    if arm is None:
        self.report({"ERROR"}, "No armature found in scene")
        return False

    return True


def build_suspect_display_list(arm, context):
    trigger_and_capture_cycles(arm)
    # Run detection (assumes find_dependency_cycles is available in scope)
    suspects = find_dependency_cycles(arm)
    warnings = find_dependency_warnings(arm)

    # Clear existing items
    items = context.scene.suspect_items
    items.clear()

    for s in suspects:
        item = items.add()
        _suspect_to_pg(s, item)

    items = context.scene.warnings
    items.clear()

    for s in warnings:
        item = items.add()
        _suspect_to_pg(s, item)

    return items


def _get_inverted_show_warnings(self):
    return not self.show_warnings


bpy.types.Scene.show_issues = BoolProperty(
    get=_get_inverted_show_warnings,
    set=lambda self, v: setattr(self, "show_warnings", not v),
)

# ---------------------------------------------------------------------------
# UIList
# ---------------------------------------------------------------------------


class SUSPECT_UL_list(bpy.types.UIList):
    def draw_item(
        self, context, layout, data, item, icon, active_data, active_propname, index
    ):
        if self.layout_type in {"DEFAULT", "COMPACT"}:
            row = layout.row(align=True)
            # Icon by issue type

            row.label(
                text=item.label,
                icon=item.icon,
            )
        elif self.layout_type == "GRID":
            layout.alignment = "CENTER"
            layout.label(text=item.bone_name)


# ---------------------------------------------------------------------------
# Panel
# ---------------------------------------------------------------------------


class SUSPECT_PT_panel(bpy.types.Panel):
    bl_label = "Dependency Cycle Inspector"
    bl_idname = "SUSPECT_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Character Workflow"

    def draw_header(self, context):
        # This draws the icon in the header
        self.layout.label(text="", icon="HIDE_OFF")

    def draw(self, context):
        layout = self.layout
        scene = context.scene

        armature = get_armature()

        if not find_suspects(self, context):
            layout.label(text="Select an (object with a) armature")
            return
        items = scene.suspect_items

        if len(items) == 0:
            layout.label(text=f"No known IK issues on '{armature.name}'")
            return

        list = "suspect_items"
        index = "suspect_active_index"
        icon = "STATUS_WARNING"
        icon_error = "STATUS_ERROR_FILLED"
        issue_warning_label = "Issue:"
        solution_consider_label = "Solution:"

        if scene.show_warnings:
            issue_warning_label = "Warning:"
            list = "warnings"
            index = "warnings_active_index"
            icon = "STATUS_WARNING_FILLED"
            icon_error = "STATUS_ERROR"
            solution_consider_label = "Consider:"

        flow = layout.grid_flow(columns=2, align=True)
        flow.prop(
            scene,
            "show_issues",
            text=f"{len(scene.suspect_items)} Issues",
            icon=icon_error,
        )
        flow.prop(
            scene, "show_warnings", text=f"{len(scene.warnings)} Warnings", icon=icon
        )
        # --- List ---
        row = layout.row()
        row.template_list(
            "SUSPECT_UL_list",
            "",
            scene,
            list,
            scene,
            index,
        )

        # --- Detail area for the active item ---
        idx = scene.suspect_active_index
        if scene.show_warnings:
            items = scene.warnings
            idx = scene.warnings_active_index

        if 0 <= idx < len(items):
            item = items[idx]
            box = layout.box()

            # Bone and controller / conflict bone
            box.label(text=f"Bone: {item.bone_name}", icon="BONE_DATA")
            if item.controller_name:
                box.label(
                    text=f"IK control: {item.controller_name}", icon="PIVOT_CURSOR"
                )
            if item.conflict_bone_name:
                box.label(
                    text=f"Conflict: {item.controller_name}", icon="CONSTRAINT_BONE"
                )

            # Issue
            col = box.column(align=True)
            col.label(text=issue_warning_label)
            draw_sentences_to_multiline(item.detail, col, wrap_width=40)

            # More info
            if item.info:
                col.separator()
                col.separator()
                col.label(text="More info:")
                draw_sentences_to_multiline(item.info, col, wrap_width=80)

            # Solution
            col.separator()
            col.separator()
            col.label(text=solution_consider_label)
            draw_sentences_to_multiline(item.solution, col, wrap_width=40)

            # --- Involved bones as buttons ---
            bones = [b for b in item.involved_bones.split("\n") if b]
            if bones:
                box.separator()
                box.label(text="Involved Bones:")
                flow = box.grid_flow(columns=2, align=True)
                for bname in bones:
                    op = flow.operator(
                        "suspect.select_bone",
                        text=bname,
                        icon="BONE_DATA",
                    )
                    op.bone_name = bname
                    op.armature_name = (
                        context.active_object.name
                        if (
                            context.active_object
                            and context.active_object.type == "ARMATURE"
                        )
                        else ""
                    )

            # --- Involved objects as buttons ---
            objs = [o for o in item.involved_objects.split("\n") if o]
            if objs:
                box.separator()
                box.label(text="Involved Objects:")
                flow = box.column(align=True)
                for oname in objs:
                    op = flow.operator(
                        "suspect.select_object",
                        text=oname,
                        icon="OBJECT_DATA",
                    )
                    op.object_name = oname


_cycle_timer_handle = None
_CYCLE_CHECK_INTERVAL = 3.0


def _run_cycle_check():
    """Do the actual detection + update the scene property."""
    scene = bpy.context.scene
    if scene is None:
        return _CYCLE_CHECK_INTERVAL

    arm = None
    if bpy.context.active_object and bpy.context.active_object.type == "ARMATURE":
        arm = bpy.context.active_object
    else:
        arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)

    if arm is None:
        return _CYCLE_CHECK_INTERVAL

    suspects = find_dependency_cycles(arm)

    # --- Only rebuild if the result actually changed ---
    new_keys = [(s.bone_name, s.issue_type) for s in suspects]
    old_keys = [(it.bone_name, it.issue_type) for it in scene.suspect_items]
    if new_keys == old_keys:
        return _CYCLE_CHECK_INTERVAL  # nothing changed, skip rebuild

    # --- Preserve selection across refresh ---
    prev_index = scene.suspect_active_index
    prev_key = None
    if 0 <= prev_index < len(scene.suspect_items):
        prev = scene.suspect_items[prev_index]
        prev_key = (prev.bone_name, prev.issue_type)

    build_suspect_display_list(arm, bpy.context)

    # Restore selection by (bone_name, issue_type) key
    if prev_key is not None:
        for i, it in enumerate(scene.suspect_items):
            if (it.bone_name, it.issue_type) == prev_key:
                scene.suspect_active_index = i
                break
        else:
            scene.suspect_active_index = 0 if len(scene.suspect_items) else -1
    else:
        scene.suspect_active_index = 0 if len(scene.suspect_items) else -1

    _tag_redraw_for_panel()

    return _CYCLE_CHECK_INTERVAL


def _tag_redraw_for_panel():
    """Force the Properties editor (and 3D view) to repaint."""
    wm = bpy.context.window_manager
    if wm is None:
        return
    for window in wm.windows:
        screen = window.screen
        if screen is None:
            continue
        for area in screen.areas:
            if area.type in {"VIEW_3D"}:
                area.tag_redraw()


def start_cycle_timer():
    """Start the 5-second refresh timer (idempotent)."""
    global _cycle_timer_handle
    if _cycle_timer_handle is not None:
        return  # already running
    _cycle_timer_handle = bpy.app.timers.register(
        _run_cycle_check,
        first_interval=_CYCLE_CHECK_INTERVAL,
        persistent=True,  # survive file load
    )


def stop_cycle_timer():
    """Stop the timer."""
    global _cycle_timer_handle
    if _cycle_timer_handle is not None:
        try:
            bpy.app.timers.unregister(_cycle_timer_handle)
        except ValueError:
            pass
        _cycle_timer_handle = None


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------

_classes = (
    SUSPECT_Item,
    SUSPECT_OT_select_bone,
    SUSPECT_OT_select_object,
    SUSPECT_OT_refresh,
    SUSPECT_UL_list,
    SUSPECT_PT_panel,
)


def registerIKissueScanner():
    for cls in _classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.suspect_items = CollectionProperty(type=SUSPECT_Item)
    bpy.types.Scene.warnings = CollectionProperty(type=SUSPECT_Item)
    bpy.types.Scene.show_warnings = BoolProperty()
    bpy.types.Scene.suspect_active_index = IntProperty(default=0)
    bpy.types.Scene.warnings_active_index = IntProperty(default=0)
    start_cycle_timer()


def unregisterIKissueScanner():
    del bpy.types.Scene.suspect_items
    del bpy.types.Scene.suspect_active_index
    del bpy.types.Scene.warnings
    del bpy.types.Scene.warnings_active_index
    del bpy.types.Scene.show_warnings
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)

    stop_cycle_timer()
