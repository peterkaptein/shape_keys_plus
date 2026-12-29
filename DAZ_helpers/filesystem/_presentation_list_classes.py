import bpy

from ...DAZ_bridge.DAZ_diffemorphic import *
from ...system.blender_filebrowser.blender_filebrowser_functions import (
    deselect_all_in_file_browser,
    get_open_file_browser_dir,
)
from ...system.utils.blender_environment_functions import refresh_context_region_ui
from .file_browser_classes import (
    DAZ_BROWSER,
    DAZ_CLOTHING_BROWSER,
    DAZ_POSE_BROWSER,
    MORPH_FILES_BROWSER,
    USER_FILES_BROWSER,
    FileBrowser,
)
from .file_browser_functions import (
    load_cws_user_file,
)
from .filesystem_base_classes import (
    base_UL_image_browser_list,
    base_filefolder_list_button,
    base_UL_file_folder_browser_list,
)

###########################################################
# Lists
###########################################################


class PK_UL_FILES_daz_folder_browser(
    bpy.types.UIList, base_UL_file_folder_browser_list
):
    bl_idname = DAZ_BROWSER.get_filebrowser_id()
    file_browser = DAZ_BROWSER
    browser_id = DAZ_BROWSER.get_id()  # For reference, for buttons
    file_type = "any"  # For reference, for file handler

class UL_FILES_daz_image_browser(bpy.types.UIList, base_UL_image_browser_list):
    bl_idname = DAZ_BROWSER.get_imagebrowser_id()
    file_browser = DAZ_BROWSER
    browser_id = DAZ_BROWSER.get_id()  # For reference, for buttons


class PK_UL_FILES_user_folder_browser(
    bpy.types.UIList, base_UL_file_folder_browser_list
):
    bl_idname = USER_FILES_BROWSER.get_filebrowser_id()
    file_browser = USER_FILES_BROWSER
    browser_id = USER_FILES_BROWSER.get_id()  # For reference, for buttons
    file_type = "any"  # For reference, for file handler

class UL_FILES_user_image_browser(bpy.types.UIList, base_UL_image_browser_list):
    bl_idname = USER_FILES_BROWSER.get_imagebrowser_id()
    file_browser = USER_FILES_BROWSER
    browser_id = USER_FILES_BROWSER.get_id()  # For reference, for buttons


class UL_FILES_morph_folder_browser(bpy.types.UIList, base_UL_file_folder_browser_list):
    bl_idname = MORPH_FILES_BROWSER.get_filebrowser_id()
    file_browser = MORPH_FILES_BROWSER
    browser_id = MORPH_FILES_BROWSER.get_id()  # For reference, for buttons
    file_type = "morph"  # For reference, for file handler

class UL_FILES_morph_image_browser(bpy.types.UIList, base_UL_image_browser_list):
    bl_idname = MORPH_FILES_BROWSER.get_imagebrowser_id()
    file_browser = MORPH_FILES_BROWSER
    browser_id = MORPH_FILES_BROWSER.get_id()  # For reference, for buttons


class UL_FILES_daz_poses_folder_browser(
    bpy.types.UIList, base_UL_file_folder_browser_list
):
    bl_idname = DAZ_POSE_BROWSER.get_filebrowser_id()
    file_browser = DAZ_POSE_BROWSER
    browser_id = DAZ_POSE_BROWSER.get_id()  # For reference, for buttons
    file_type = "poses"  # For reference, for file handler

class UL_FILES_daz_poses_image_browser(bpy.types.UIList, base_UL_image_browser_list):
    bl_idname = DAZ_POSE_BROWSER.get_imagebrowser_id()
    file_browser = DAZ_POSE_BROWSER
    browser_id = DAZ_POSE_BROWSER.get_id()  # For reference, for buttons

class UL_FILES_daz_clothing_folder_browser(
    bpy.types.UIList, base_UL_file_folder_browser_list
):
    bl_idname = DAZ_CLOTHING_BROWSER.get_filebrowser_id()
    file_browser = DAZ_CLOTHING_BROWSER
    browser_id = DAZ_CLOTHING_BROWSER.get_id()  # For reference, for buttons
    file_type = "clothing"  # For reference, for file handler

class UL_FILES_daz_clothing_image_browser(bpy.types.UIList, base_UL_image_browser_list):
    bl_idname = DAZ_CLOTHING_BROWSER.get_imagebrowser_id()
    file_browser = DAZ_CLOTHING_BROWSER
    browser_id = DAZ_CLOTHING_BROWSER.get_id()  # For reference, for buttons

###########################################################
# Operatoras / Buttons
###########################################################

class OBJECT_OT_file_folder_toggle(bpy.types.Operator, base_filefolder_list_button):
    bl_idname = "object.folder_toggle_openclose_daz"
    bl_label = ""
    bl_description = "Open file / folder"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return True

    def execute(self, context):

        self.set_my_index_as_selected_index()

        filebrowser:FileBrowser=self.get_file_browser()
        
        tree_node = filebrowser.find_file_node(self.tree_node_path)
        if tree_node:
            tree_node.isopen = not tree_node.isopen
            filebrowser.refresh_folders(
                self.tree_node_path, tree_node, search_depth=0
            )
            # When done:
            refresh_context_region_ui(context)
    

        return {"FINISHED"}


class OBJECT_OT_folder_open_daz_file(bpy.types.Operator, base_filefolder_list_button):
    bl_idname = "object.folder_open_daz_file"
    bl_label = ""
    bl_description = "Open file / folder"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return True

    def execute(self, context):

        self.set_my_index_as_selected_index()

        if self.tree_node_path:
            load_cws_user_file(self.tree_node_path, file_type=self.file_type)

        return {"FINISHED"}


class OBJECT_OT_load_daz_assets(bpy.types.Operator):
    bl_idname = "object.load_daz_assets"
    bl_label = "Open selected DAZ assets"
    bl_description = ""
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return True

    def execute(self, context):
        selected_files = DAZ_BROWSER.selected_files
        selected_dir = get_open_file_browser_dir()

        print(selected_files)
        load_DAZ_assets(self, context, selected_dir, selected_files, "")

        # Done, deselect all
        deselect_all_in_file_browser()

        return {"FINISHED"}


class OBJECT_OT_load_daz_chimp(bpy.types.Operator):
    bl_idname = "object.load_daz_chimp"
    bl_label = "Open DAZ chimp"
    bl_description = ""
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return True

    def execute(self, context):

        load_DAZ_assets(
            self,
            context,
            filepath="/home/peterkaptein/mnt/Library/3d/daz 3d/studio/my library/animals/am/chimpanzee/standard figures/chimpanzee - black with pink skin.duf",
        )

        return {"FINISHED"}


class IMAGE_OT_select_image(bpy.types.Operator):
    """Select an image from the folder browser"""

    bl_idname = "image.select_from_folder"
    bl_label = "Select Image"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    filepath: bpy.props.StringProperty()  # type: ignore

    def execute(self, context):
        # Store the selected path on the scene (or wherever you need it)
        filepath = self.filepath

        if filepath:
            if "pose" in filepath.lower():
                self.report({"INFO"}, "Loading pose...")
                load_daz_pose(self, full_path=filepath)
            elif "material" in filepath.lower():
                load_daz_materials(self, filepath)
            elif "morph" in filepath.lower():
                load_daz_morphs(self, filepath)
            elif "apply" in filepath.lower():
                apply_daz_character(filepath)
            else:
                self.report({"INFO"}, "Loading DAZ asset...")
                load_DAZ_assets(self, context, filepath=filepath)

            self.report({"INFO"}, f"Selected: {self.filepath}")
        else:
            self.report({"INFO"}, "No filepath on this item")

        return {"FINISHED"}


classes = (
    DazFolderEnums,
    OBJECT_OT_load_daz_assets,
    OBJECT_OT_file_folder_toggle,
    OBJECT_OT_folder_open_daz_file,
    IMAGE_OT_select_image,
    PK_UL_FILES_user_folder_browser,
    UL_FILES_morph_folder_browser,
    UL_FILES_daz_clothing_folder_browser,
    UL_FILES_daz_poses_folder_browser,
    PK_UL_FILES_daz_folder_browser,
    OBJECT_OT_load_daz_chimp,
)


def register_daz_folders_lists():
    for cls in classes:
        register_class(cls)


def unregister_daz_folders_lists():
    for cls in reversed(classes):
        unregister_class(cls)
