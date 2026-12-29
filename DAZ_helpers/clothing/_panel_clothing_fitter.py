from pathlib import *

import bpy

from ...DAZ_bridge.DAZ_diffemorphic import *
from ...system.utils.blender_environment_functions import (
    show_default_cursor,
    show_spinning_cursor,
)
from ...system.utils.blender_ui_control_functions import create_panel
from ...utils.class_registration_functions import *
from ..filesystem.file_browser_classes import DAZ_CLOTHING_BROWSER  # type: ignore
from ..models.models_conversion_data import *
from ..posing.pose_import_export_functions import *
from ..shapekeys.shapekey_baking_functions import bake_bodyshape_to_shapekey
from ..utils.checks_functions import is_armature, is_mesh
from ..utils.daz_object_type_identification_functions import (
    filter_only_meshes,
)
from ..utils.selected_object_functions import getClothingMeshes  # type: ignore
from .clothing_event_handlers import mesh_selection_updated
from .clothing_parenting_functions import bindClothingToCharacter
from .clothing_simulation_functions import (
    create_cloth_simulation,
    draw_clothing_sim_input_settings,
)

# ==================================================
# SAVE


class VIEW3D_PT_clothingfit_manager(bpy.types.Panel):
    """N-Panel Wrapper UI"""

    bl_label = "Clothing/hair/wearables"
    bl_idname = "VIEW3D_PT_vlothing_fitter"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Character Workflow"

    def draw_header(self, context):
        # This draws the icon in the header
        self.layout.label(text="", icon="MOD_CLOTH")

    def draw(self, context):

        layout = self.layout
        scene = context.scene
        obj = context.active_object

        source_object = get_selected_mesh()
        selectedCLothing = getClothingMeshes()


        if not source_object:
            layout.label(text="Select an object", icon="OBJECT_DATA")
            return

        if not is_mesh(source_object) and not is_armature(source_object):
            layout.label(text="Select a mesh-object and/or an armature to fit clothing")

        if is_mesh(source_object):

            children=source_object.parent.children

            if panel := create_panel(
                layout,
                panel_id="dji9876ojjoidio",
                panel_name="Load DAZ clothing",
                icon="FILE_FOLDER",
            ):
                DAZ_CLOTHING_BROWSER.present_filebrowser(context, panel)


            if not selectedCLothing:
                layout.label(text="Select at least one clothing item")
        
        if is_mesh(source_object) and (panel := create_panel(
            layout,
            panel_id="dji9ojjoidio",
            panel_name="Clothing conversion",
            icon="MOD_MIRROR",
        )):
            layout=panel
            # Actions on selected clothing
            if selectedCLothing:
                itemstxt="items" 
                if len(selectedCLothing)==1:
                    itemstxt="item"

                layout.label(text=f"With {len(selectedCLothing)} clothing {itemstxt}:")
                layout.operator("object.bind_clothing_to_character", icon="MOD_CLOTH")
                layout.operator(
                    "object.bind_clothing_sim_to_clothing", icon="MOD_NOISE"
                )

            for item in selectedCLothing:
                layout.label(text=item.name, icon="MOD_CLOTH")

            # Display the custom object selection input
            layout.label(text="To:")
            layout.label(text=source_object.name, icon="PROP_CON")
            if selectedCLothing:
                layout.operator("object.bake_bodyshape_to_clothing")

        if is_mesh(source_object) and (panel := create_panel(
            layout,
            panel_id="dji9ojgfdjoidio",
            panel_name="Clothing simulation",
            icon="FORCE_VORTEX",
        )):
            layout=panel
            for item in children:
                if item==source_object:
                    continue

                if is_mesh(source_object) and (panel := create_panel(
                    layout,
                    panel_id=f"panel_sim_{item.name}",
                    panel_name=item.name,
                    icon="MOD_CLOTH",
                )):
                    draw_clothing_sim_input_settings(context,panel,item)    
                
        layout = self.layout
        if is_armature(context.active_object):
            # Display the dynamic dropdown field
            layout.separator()
            layout.label(text="Save matching pose:")

            layout.label(text=f"{obj.name}", icon="ARMATURE_DATA")
            layout.operator("object.save_pose")
            layout.prop(scene, "saved_pose_files", text="")
            layout.operator("object.apply_dropdown_pose", icon="ARMATURE_DATA")
        else:
            layout.label(text="Select clothing armature, set pose")


class OBJECT_OT_ConvertToG8(bpy.types.Operator):
    """Scan the active object and its armature data block for properties"""

    bl_idname = "object.identify_daz_mesh_type"
    bl_label = "Identify mesh type"
    bl_options = {"INTERNAL"}  # noqa: RUF012

    def execute(self, context):
        show_spinning_cursor()
        bindClothingToCharacter()
        show_default_cursor()
        return {"FINISHED"}


class OBJECT_OT_BindClothesToG8(bpy.types.Operator):
    """Scan the active object and its armature data block for properties"""

    bl_idname = "object.bind_clothing_to_character"
    bl_label = "Fit and bind clothing"
    bl_options = {"INTERNAL"}  # noqa: RUF012

    def execute(self, context):
        # Preconditions:
        # - Target mesh (G8 body) has been selected in the panel
        # - Clothing meshes have been selected in scene
        show_spinning_cursor()
        bindClothingToCharacter()
        show_default_cursor()
        return {"FINISHED"}


class OBJECT_OT_BindClothSimulationToClothing(bpy.types.Operator):
    bl_idname = "object.bind_clothing_sim_to_clothing"
    bl_label = "Bind lothing simulation"
    bl_options = {"INTERNAL"}  # noqa: RUF012

    def execute(self, context):
        # Preconditions:
        # - Target mesh (G8 body) has been selected in the panel
        # - Clothing meshes have been selected in scene

        clothing = getClothingMeshes()
        show_spinning_cursor()
        for item in clothing:
            create_cloth_simulation(item)

        show_default_cursor()
        return {"FINISHED"}


class OBJECT_OT_BakeBodyshapeToClothing(bpy.types.Operator):
    bl_idname = "object.bake_bodyshape_to_clothing"
    bl_label = "Bake current bodyshape to clothing"
    bl_options = {"INTERNAL"}  # noqa: RUF012

    def execute(self, context):
        # Preconditions:
        # - Target mesh (G8 body) has been selected in the panel
        # - Clothing meshes have been selected in scene

        character = get_selected_mesh()
        clothing = getClothingMeshes()
        show_spinning_cursor()
        for item in clothing:
            bake_bodyshape_to_shapekey(character, item)

        show_default_cursor()
        return {"FINISHED"}


# 2. Operator Button: Fires when clicking "Apply Selected Pose"
class OBJECT_OT_ApplyDropdownPose(bpy.types.Operator):
    bl_label = "Apply Selected Pose"
    bl_idname = "object.apply_dropdown_pose"
    bl_description = (
        "Loads the selected JSON file and applies it to the active armature"
    )

    @classmethod
    def poll(cls, context):
        # Button is only clickable if an Armature is selected and the file isn't empty
        return (
            context.active_object
            and context.active_object.type == "ARMATURE"
            and context.scene.saved_pose_files not in {"NONE", "ERROR"}
        )

    def execute(self, context):
        armature_obj = context.active_object
        filename = context.scene.saved_pose_files

        # Call your existing import function (assumed to be available in your environment)
        # Replacing the explicit module reference with a fallback indicator for runtime
        try:
            # We call the function name we wrote in the previous step
            import_and_apply_pose_from_json(armature_obj, filename=filename)
            self.report({"INFO"}, f"Successfully applied pose: {filename}")
        except NameError:
            self.report(
                {"WARNING"},
                "Loaded data, but 'import_and_apply_pose_from_json' function wasn't found in this specific script run.",
            )

        return {"FINISHED"}


# 2. Operator Button: Fires when clicking "Apply Selected Pose"
class OBJECT_OT_SavePose(bpy.types.Operator):
    bl_label = "Save Pose"
    bl_idname = "object.save_pose"
    bl_description = "Saves posa as JSON file"

    @classmethod
    def poll(cls, context):
        # Button is only clickable if an Armature is selected and the file isn't empty
        return context.active_object and context.active_object.type == "ARMATURE"

    def execute(self, context):
        armature_obj = context.active_object
        filename = context.scene.saved_pose_files

        # Call your existing import function (assumed to be available in your environment)
        # Replacing the explicit module reference with a fallback indicator for runtime
        try:
            # We call the function name we wrote in the previous step
            export_armature_pose_to_json(armature_obj, filename=armature_obj.name)
            self.report({"INFO"}, f"Successfully applied pose: {armature_obj.name}")
        except NameError:
            self.report(
                {"WARNING"},
                "Loaded data, but 'import_and_apply_pose_from_json' function wasn't found in this specific script run.",
            )

        return {"FINISHED"}


class ToggleBrowserPropertiesBelowOutliner(bpy.types.Operator):
    """Toggle the area below the Outliner between File Browser and Properties"""

    bl_idname = "screen.toggle_browser_props_below_outliner"
    bl_label = "Toggle Browser/Properties"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    def execute(self, context):
        # 1. Find the Outliner area
        outliner_area = None
        for area in context.screen.areas:
            if area.type == "OUTLINER":
                outliner_area = area
                break

        if not outliner_area:
            self.report({"ERROR"}, "No Outliner found in current screen.")
            return {"CANCELLED"}

        # 2. Find the area below the Outliner
        target_area = self._find_area_below(context, outliner_area)

        if not target_area:
            self.report({"ERROR"}, "Could not find an area below the Outliner.")
            return {"CANCELLED"}

        # 3. Toggle type
        if target_area.type == "FILE_BROWSER":
            target_area.type = "PROPERTIES"
        else:
            target_area.type = "FILE_BROWSER"

        # Force UI redraw
        target_area.tag_redraw()

        return {"FINISHED"}

    def _find_area_below(self, context, outliner_area):
        """Find the area whose top edge is closest to the Outliner's bottom edge and horizontally overlaps"""
        best_area = None
        min_gap = float("inf")

        # Outliner bottom edge Y coordinate (Blender Y axis is upward, area.y is bottom-left corner)
        outliner_bottom = outliner_area.y
        outliner_left = outliner_area.x
        outliner_right = outliner_area.x + outliner_area.width

        for area in context.screen.areas:
            if area == outliner_area:
                continue

            # Check if horizontally overlaps
            area_left = area.x
            area_right = area.x + area.width
            horizontal_overlap = not (
                area_right <= outliner_left or area_left >= outliner_right
            )

            if not horizontal_overlap:
                continue

            # Calculate vertical gap: target area's top edge should be close to Outliner's bottom edge
            area_top = area.y + area.height
            gap = (
                outliner_bottom - area_top
            )  # Positive value means target area is below Outliner

            # Allow small pixel errors, and target must be below (gap >= -5)
            if -5 <= gap < min_gap:
                min_gap = gap
                best_area = area

        return best_area


# -------------------------------------------------------------------
# 5. Registration
# -------------------------------------------------------------------
classes = (
    VIEW3D_PT_clothingfit_manager,
    OBJECT_OT_ConvertToG8,
    OBJECT_OT_BindClothesToG8,
    OBJECT_OT_SavePose,
    OBJECT_OT_ApplyDropdownPose,
    OBJECT_OT_BakeBodyshapeToClothing,
    ToggleBrowserPropertiesBelowOutliner,
    OBJECT_OT_BindClothSimulationToClothing,
)


def register_clothingfitter_panel():
    for cls in classes:
        register_class(cls)

    # Register the PointerProperty to the scene data block
    bpy.types.Scene.my_target_mesh = bpy.props.PointerProperty(
        name="Target Mesh",
        type=bpy.types.Object,
        poll=filter_only_meshes,  # Forces the eyedropper/list to show ONLY meshes
        update=mesh_selection_updated,  # Fires the callback function on change
    )

    # We assign a dynamic function to 'items' instead of a static hardcoded list
    bpy.types.Scene.saved_pose_files = bpy.props.EnumProperty(
        name="Select Pose File",
        description="Scans the .blend folder path dynamically for pose documents",
        items=get_pose_files_callback,
    )


def unregister_clothingfitter_panel():
    for cls in reversed(classes):
        unregister_class(cls)

    del bpy.types.Scene.my_target_mesh
    del bpy.types.Scene.saved_pose_files
