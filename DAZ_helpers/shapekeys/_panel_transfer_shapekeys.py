import bpy

from ...memory import *
from ...panels.shape_keys_tree import *
from ...system.utils.blender_environment_functions import show_default_cursor, show_spinning_cursor
from ...views.shape_keys_ui_list import *
from ..filesystem.file_browser_classes import (
    MORPH_FILES_BROWSER,
)
from ..filesystem.filesystem_base_classes import draw_separator
from ..utils.checks_functions import is_armature
from ..utils.selected_object_functions import (
    get_selected_mesh,
    getClothingMeshes,
)
from .fix_shapekeys.fix_height_functions import fix_body_size, scale_bodypart  # type: ignore # noqa: I001
from .fix_shapekeys.fix_limbs_functions import blend_from_shape, reset_head_from_shape
from .fix_shapekeys.fix_vertex_positions import (
    move_selected_to_target,
    shapekeys_fix_Face,
    shapekeys_fix_fingerts_toes,
    shapekeys_fix_limb_positions,
)
from .preview_region import remove_preview
from .shapekey_extract_functions import bake_current_shape, extract_shape_delta
from .shapekey_transfer_functions import *
from .supersmooth_old_A import (
    get_selected_vertex_group_name,
)
from .supersmoother_folds import close_facing_away_faces_posed
from .supersmoother_folds_old import smooth_closed_region, smooth_overlapping_meshes_posed
from .supersmoother_folds_oprimized import close_facing_away_faces_posed_optimized
from .supersmoother_functions import (
    CORRECTIVE_SMOOTH,
    LAPCACIAN_SMOOTH,
    add_correctivelaplacian_smooth_to_shapekey,
    set_corrective_smooth,
    set_laplacian_smooth,
)
from .supersmoother_volumepreserving_laplacian import smooth_laplacian_volume_preserving


# ------------------------------------------------------------------------
# UI
# ------------------------------------------------------------------------
class ShapekeyTransferPanel(bpy.types.Panel):
    bl_label = "Shapekeys"
    bl_idname = "DAZ_PT_ShapekeyTransfer"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Character Workflow"

    def draw_header(self, context):
        # This draws the icon in the header
        self.layout.label(text="", icon="MOD_BEVEL")  # ARROW_LEFTRIGHT

    @classmethod
    def poll(cls, context):
        obj = get_selected_mesh()

        return obj and not is_armature(obj)

    def draw(self, context):

        tree: PkTree = memory.trees[TREE_SK_TRANSFER_NAME]

        layout = self.layout.box()

        selections = []
        selected_objects = getClothingMeshes()
        target_object = get_selected_mesh()

        if not target_object:
            layout.label(text="Select an object")
            return

        # Get tree from target_object
        tree.checkStatus(target_object)
        keys_selected = tree.getShapekeysAreSelected()
        selections = tree.getSelectedShapekeyNames()
        target_shape_key = target_object.active_shape_key
        if panel := create_panel(
            layout,
            panel_id="djio0lod0oooidio",
            panel_name="Load DAZ morph files",
            icon="FILE_FOLDER",
        ):
            # Define dependencies
            def handle_text_change(context, list, text):
                MORPH_FILES_BROWSER.refresh_folders(text)

            # Define sources
            MORPH_FILES_BROWSER.text_change_method = handle_text_change
            MORPH_FILES_BROWSER.present_filebrowser(context, layout)

        if not target_shape_key or target_shape_key.name == "Basis":
            layout.label(text="Select a shape key")

        if (
            target_shape_key
            and target_shape_key.name != "Basis"
            and (
                panel := create_panel(
                    layout,
                    panel_id="djio00oooidio",
                    panel_name="Fix length/height",
                    icon="TOOL_SETTINGS",
                )
            )
        ):
            panel.label(text=f"On '{target_shape_key.name}':")
            panel.label(text="Fix/adjust torso:")
            panel.operator("object.shapekey_fix_size", icon="MOD_LENGTH")
            panel.operator("object.shapekey_fix_elbows_crotch", icon="PIVOT_CURSOR")
            panel.operator("object.shapekey_fix_fingers", icon="PIVOT_CURSOR")
            panel.operator("object.shapekey_reset_fingers", icon="VIEW_PAN")
            panel.operator("object.shapekey_reset_head", icon="BACK")

            panel.label(text="Fix/adjust head:")
            panel.operator("object.shapekey_scale_head", icon="CURVE_NCIRCLE")
            panel.operator("object.shapekey_fix_face", icon="PIVOT_CURSOR")

        if (
            target_shape_key
            and target_shape_key.name != "Basis"
            and (
                panel := create_panel(
                    layout,
                    panel_id="djio00oosmoooidio",
                    panel_name="Extract and bake shape keys",
                    icon="MOD_SMOOTH",
                )
            )
        ):
            panel.operator("object.shapekey_extract_from_source", icon="PIVOT_CURSOR")
            panel.operator("object.shapekey_extract_from_self", icon="PIVOT_CURSOR")

        if (
            target_shape_key
            and target_shape_key.name != "Basis"
            and (
                panel := create_panel(
                    layout,
                    panel_id="djio00oosmoooidio",
                    panel_name="Smooth posing bends/folds",
                    icon="MOD_SMOOTH",
                )
            )
        ):
            panel.label(text=f"On shapekey '{target_shape_key.name}':")
            panel.label(text="Fix intersecting bodyparts",icon="MOD_OFFSET")
            panel.operator("object.shapekey_preview_overlapping", icon="HIDE_OFF")
            panel.operator("object.shapekey_smooth_overlapping", icon="OVERLAY")
            panel.operator("object.shapekey_smooth_selected", icon="MOD_SMOOTH")
            panel.label(text="Fix folds",icon="IPO_EASE_IN")
            row = panel.row(align=True)
            row.operator("object.shapekey_laplacian_smooth", icon="FORWARD")

            mod_A = target_object.modifiers.get(CORRECTIVE_SMOOTH)
            mod_B = target_object.modifiers.get(LAPCACIAN_SMOOTH)
            if mod_B and mod_A:
                selected_vertext_group_name = get_selected_vertex_group_name(
                    target_object
                )
                alert = row.alert = mod_B.vertex_group != selected_vertext_group_name

                if selected_vertext_group_name:
                    row = panel.row(align=True)
                    draw_separator(row, 6)
                    row.label(text=f"Vertex group: '{mod_B.vertex_group}'")
                    row.alert = alert
                else:
                    row = panel.row(align=True)
                    draw_separator(row, 6)
                    row.label(text="Select a vertex group for smoothing weights")

                if alert:
                    row = panel.row(align=True)
                    draw_separator(row, 6)
                    row.label(
                        text="This is not your current vertex group",
                        icon="STATUS_WARNING",
                    )
                    row.alert = True

                row = panel.row(align=True)
                draw_separator(row, 6)
                row.prop(
                    mod_A,
                    "show_viewport",
                    text="Show corrective smoothing",
                    toggle=False,
                )

                row = panel.row(align=True)
                draw_separator(row, 6)
                row.prop(mod_A, "factor", text="Smooth factor")

                row = panel.row(align=True)
                draw_separator(row, 6)
                row.prop(mod_A, "iterations", text="Repeat")

                row = panel.row(align=True)
                draw_separator(row, 6)
                row.prop(
                    mod_B,
                    "show_viewport",
                    text="Show laplacian smoothing",
                    toggle=False,
                )

                row = panel.row(align=True)
                draw_separator(row, 6)
                row.prop(mod_B, "lambda_factor", text="Smooth factor")

                row = panel.row(align=True)
                draw_separator(row, 6)
                row.prop(mod_B, "iterations", text="Repeat")

            panel.operator("object.shapekey_apply_laplacian_smooth", icon="MESH_DATA")

        if panel := create_panel(
            layout,
            panel_id="djio000oidio",
            panel_name="Transfer shape keys",
            icon="PROP_CON",
        ):
            panel.label(text="From:")
            panel.label(text=target_object.name, icon="PROP_CON")
            # ---------------------------
            # SHAPEKEY BOX
            # ---------------------------
            panel.label(text=f"To {len(selected_objects)!s} selected targets:")
            if selected_objects:
                for item in selected_objects:
                    panel.label(text=item.name, icon="OUTLINER_DATA_MESH")

            if not keys_selected:
                panel.label(text="Select one or more shape keys below:")
            else:
                panel.label(text=f"{len(selections)!s} shape keys selected:")

            active_key = context.object.active_shape_key
            draw_shapekey_list_box(
                panel, target_object, active_key, selections, minimized=True
            )

            layout.separator()

            if tree and keys_selected and selected_objects:
                panel.operator(
                    "object.shapekey_transfer",
                    text=f"Transfer {len(selections)!s} selected keys to target(s)",
                    icon="COPYDOWN",
                )
            if not selected_objects:
                panel.label(text="Select one or more objects")

        # col.operator("object.vertexgroup_transfer", text="Copy Vertex Groups", icon="GROUP_VERTEX")


# ------------------------------------------------------------------------
# Shapekey transfer (Mesh + Curve)
# ------------------------------------------------------------------------
class ShapekeyTransferOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_transfer"
    bl_label = "Transfer Shapekeys"
    bl_description = (
        "Transfer shapekeys from selected source objects to active target object"
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekeys = len(get_selected_key_names(context.object))

        self.bl_label = f"Transfer {selected_shapekeys!s} Shapekeys"
        return selected_shapekeys > 0

    def execute(self, context):

        print("ShapekeyTransferOperator: Do tests")
        if context.mode != "OBJECT":
            self.report({"ERROR"}, "Operator must be run in Object mode.")
            return {"CANCELLED"}

        selected_objects = getClothingMeshes()
        source_object = get_selected_mesh()

        if not selected_objects:
            self.report(
                {"ERROR"},
                "Select at least one source object and one target object (active).",
            )
            return {"CANCELLED"}

        source_object = context.view_layer.objects.active
        if source_object is None:
            self.report({"ERROR"}, "No active (target) object selected.")
            return {"CANCELLED"}

        if source_object.type not in {"MESH"}:
            self.report({"ERROR"}, "Target object must be a Mesh.")
            return {"CANCELLED"}

        print("ShapekeyTransferOperator: Pass tests")

        core_settings = bpy.context.scene.shape_keys_tools
        copy_folder_structure = core_settings.copy_folder_structure
        overwrite_existing = core_settings.overwrite_existing

        for target_object in selected_objects:
            print("Transfer to", target_object.name, " from ", source_object.name)
            if target_object != source_object:
                transfer_shapekeys(
                    self,
                    source_object,
                    target_object,
                    overwrite_existing,
                    copy_folder_structure,
                )

        return {"FINISHED"}


class ShapekeyFixBodySizeOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_fix_size"
    bl_label = "Fix body length"
    bl_description = (
        "Transfer shapekeys from selected source objects to active target object"
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        selected_object = get_selected_mesh()
        active_shape_key = context.object.active_shape_key

        fix_body_size(selected_object, active_shape_key.name)
        # shapekeys_fix_limb_positions(selected_object,active_shape_key)

        return {"FINISHED"}


class ShapekeyFixJointsOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_fix_elbows_crotch"
    bl_label = "Center hands/elbows/knees/feet/crotch"
    bl_description = (
        "Transfer shapekeys from selected source objects to active target object"
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        selected_object = get_selected_mesh()
        active_shape_key = context.object.active_shape_key

        shapekeys_fix_limb_positions(selected_object, active_shape_key)

        return {"FINISHED"}

class ShapekeyExtractFromSourceMeshOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_extract_from_source"
    bl_label = "Extract target shape to shapekey"
    bl_description = (
        "Extracts shape key from a given mesh. Handy when you have characters without shape eky info"
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        target_obj = get_selected_mesh()
        source_obj = getClothingMeshes()[0]
        extract_shape_delta(source_obj, target_obj, shape_key_name="Delta_A")

        return {"FINISHED"}

class ShapekeyExtractFromSelfOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_extract_from_self"
    bl_label = "Bake current shape as new shape key"
    bl_description = (
        "Extracts shape key from a given mesh. Handy when you have characters without shape eky info"
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        selected_object = get_selected_mesh()
        bake_current_shape(selected_object, shape_key_name="Baked", apply_existing=False)

        return {"FINISHED"}


class ShapekeyFixFaceOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_fix_face"
    bl_label = "Center the eyes"
    bl_description = (
        "Transfer shapekeys from selected source objects to active target object"
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        selected_object = get_selected_mesh()
        selected_shapekey = context.object.active_shape_key
        shapekeys_fix_Face(selected_object, selected_shapekey)

        return {"FINISHED"}


class ShapekeyResetFingersOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_reset_fingers"
    bl_label = "Reset fingers and toes"
    bl_description = (
        "Copies toes and finger-shapes from given shape key. 'Basis' is default."
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        selected_object = get_selected_mesh()

        target_shape_key = selected_object.active_shape_key

        blend_from_shape(selected_object, target_shape_key)

        return {"FINISHED"}


class ShapekeyFixFingersOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_fix_fingers"
    bl_label = "Fix fingers and toes"
    bl_description = (
        "Copies toes and finger-shapes from given shape key. 'Basis' is default."
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        selected_object = get_selected_mesh()

        target_shape_key = selected_object.active_shape_key

        shapekeys_fix_fingerts_toes(selected_object, target_shape_key)

        return {"FINISHED"}


class ShapekeyResetHeadOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_reset_head"
    bl_label = "Reset head to base shape"
    bl_description = "Copies head from given shape key. 'Basis' is default."
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        selected_object = get_selected_mesh()

        target_shape_key = selected_object.active_shape_key

        reset_head_from_shape(selected_object, target_shape_key)

        return {"FINISHED"}


class ShapekeyScaleHeadOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_scale_head"
    bl_label = "Scale head to match base shape"
    bl_description = "Copies head from given shape key. 'Basis' is default."
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        selected_object = get_selected_mesh()

        target_shape_key = selected_object.active_shape_key

        # Properly position center of head
        move_selected_to_target(
            selected_object,
            vertex_group_name="selector_head",
            target_shapekey=target_shape_key,
            size=0.15,
        )
        # Scale to proper size
        scale_bodypart(
            selected_object, target_shape_key, "selector_head", "selector_head_scale"
        )

        return {"FINISHED"}



class ShapekeySetLaplacianSmootOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_laplacian_smooth"
    bl_label = "Set laplacian Smooth"
    bl_description = (
        "Uses vertex groups to define boundaries. Helps to smooth comples folds."
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_object = get_selected_mesh()
        smoother = selected_object.modifiers.get(LAPCACIAN_SMOOTH)

        return True

    def execute(self, context):

        selected_object = get_selected_mesh()
        selected_vertext_group_name = get_selected_vertex_group_name(selected_object)

        set_corrective_smooth(
            obj=selected_object,
            vertex_group_name=selected_vertext_group_name,
        )
        set_laplacian_smooth(
            obj=selected_object,
            vertex_group_name=selected_vertext_group_name,
        )

        return {"FINISHED"}


class ShapekeyApplyLaplacianSmootOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_apply_laplacian_smooth"
    bl_label = "Bake Smooth to shapekey"
    bl_description = (
        "Uses vertex groups to define boundaries. Helps to smooth comples folds."
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        selected_object = get_selected_mesh()

        add_correctivelaplacian_smooth_to_shapekey(obj=selected_object)

        return {"FINISHED"}

class ShapekeySmooth_overlapping_previewOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_preview_overlapping"
    bl_label = "Preview intersection"
    bl_description = (
        "Uses vertex groups to define boundaries. Helps to smooth comples folds."
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        selected_object = get_selected_mesh()
        selected_vertex_group_name = get_selected_vertex_group_name(selected_object)
        show_spinning_cursor()

        remove_preview(selected_object)
        close_facing_away_faces_posed_optimized(obj=selected_object,steps=2 ,preview_only=True,vertex_group_name=selected_vertex_group_name)
          
        show_default_cursor()
        return {"FINISHED"}

class ShapekeySmooth_overlapping_facesOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_smooth_overlapping"
    bl_label = "Flatten intersection"
    bl_description = (
        "Uses vertex groups to define boundaries. Helps to smooth comples folds."
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        selected_object = get_selected_mesh()
        selected_vertex_group_name = get_selected_vertex_group_name(selected_object)
        show_spinning_cursor()

        remove_preview(selected_object)
        close_facing_away_faces_posed_optimized(obj=selected_object,steps=2,vertex_group_name=selected_vertex_group_name)
        #smooth_laplacian_volume_preserving(obj=selected_object,vertex_group_name=selected_vertex_group_name)
        
        show_default_cursor()
        return {"FINISHED"}

class ShapekeySmooth_selected_regionOperator(bpy.types.Operator):
    """Transfer non-duplicate shapekeys from selected source objects to the active target object."""

    bl_idname = "object.shapekey_smooth_selected"
    bl_label = "Smooth weight-painted region"
    bl_description = (
        "Uses vertex groups to define boundaries. Helps to smooth comples folds."
    )
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        selected_shapekey = context.object.active_shape_key
        return selected_shapekey

    def execute(self, context):

        selected_object = get_selected_mesh()
        selected_vertex_group_name = get_selected_vertex_group_name(selected_object)

        smooth_laplacian_volume_preserving(obj=selected_object,vertex_group_name=selected_vertex_group_name)

        return {"FINISHED"}



# ------------------------------------------------------------------------
# Register / Unregister
# ------------------------------------------------------------------------
classes = (
    ShapekeyTransferPanel,
    ShapekeyTransferOperator,
    ShapekeyFixJointsOperator,
    ShapekeyResetFingersOperator,
    ShapekeyFixFaceOperator,
    ShapekeyScaleHeadOperator,
    ShapekeyResetHeadOperator,
    ShapekeyFixBodySizeOperator,
    ShapekeyFixFingersOperator,
    ShapekeySetLaplacianSmootOperator,
    ShapekeyApplyLaplacianSmootOperator,
    ShapekeySmooth_overlapping_facesOperator,
    ShapekeySmooth_selected_regionOperator,
    ShapekeySmooth_overlapping_previewOperator,
    ShapekeyExtractFromSourceMeshOperator,
    ShapekeyExtractFromSelfOperator

)


def register_transfer_shapekeys_panel():
    for cls in classes:
        register_class(cls)

    bpy.types.Scene.name_only = bpy.props.BoolProperty(
        name="Name Only",
        description="Create shape keys with names only, without copying deformation data",
        default=False,
    )
    bpy.types.Scene.active_only = bpy.props.BoolProperty(
        name="Active Only",
        description="Only copy unmuted (active) shape keys and their animations",
        default=True,
    )

    bpy.types.Scene.overwrite_existing = bpy.props.BoolProperty(
        name="Overwrite existing",
        description="Overwrite existing shake keys",
        default=True,
    )


def unregister_transfer_shapekeys_panel():
    for cls in classes:
        unregister_class(cls)

    delete_var(bpy.types.Scene, "name_only", bpy.types.Scene.name_only)
    delete_var(bpy.types.Scene, "active_only", bpy.types.Scene.active_only)
