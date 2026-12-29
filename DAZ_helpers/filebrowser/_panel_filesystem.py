import bpy

from ...DAZ_bridge.DAZ_diffemorphic import *
from ...utils.class_registration_functions import register_class, unregister_class
from ..filesystem.file_browser_classes import (
    DAZ_BROWSER,
    FileTreeNodeForUI,
)
from ..filesystem.filesystem_base_classes import UIList_BaseContent  # type: ignore

# ----------------------------------------------------------------------
# 7. The Panel
# ----------------------------------------------------------------------


class FILE_PT_DAZ_Assets_library_panel(bpy.types.Panel):
    bl_label = "DAZ Assets Loader"
    bl_idname = "VIEW3D_PT_DAZ_file_browser"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Character Workflow"
    bl_order = -10

    # bl_idname = "VIEW3D_PT_file_system"
    # bl_space_type = 'VIEW_3D'
    # bl_region_type = 'UI'
    # bl_category = 'Character Workflow'
    def draw_header(self, context):
        # This draws the icon in the header
        self.layout.label(text="", icon="FILE_FOLDER")  # ARROW_LEFTRIGHT

    def draw(self, context):
        layout = self.layout.box()

        layout.operator("object.load_daz_chimp")

        DAZ_BROWSER.present_filebrowser(context,layout)

classes = (
    UIList_BaseContent,
    FILE_PT_DAZ_Assets_library_panel,
)


def register_daz_folders_panel():
    for cls in classes:
        register_class(cls)


def unregister_daz_folders_panel():
    for cls in reversed(classes):
        unregister_class(cls)

addon_keymaps = []
