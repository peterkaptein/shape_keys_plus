from typing import Callable  # noqa: UP035

import bpy

from ...DAZ_bridge.DAZ_diffemorphic import (  # type: ignore
    GENESIS_ITEM_TYPES,
    GENESIS_VERSION_TYPE,
    DazFolderEnums,
)
from ...system.blender_filebrowser.blender_filebrowser_functions import (
    set_file_browser_directory,
)
from ...system.utils.defer_actions import defer_action
from ...utils.class_registration_functions import register_class, unregister_class  # type: ignore
from ..utils.checks_functions import enum_has_id
from ..utils.daz_object_type_identification_functions import get_daz_folder
from ..utils.user_file_context_functions import *
from .filesystem_base_classes import BaseFileBrowser, FileTreeNode, UIList_BaseContent
from .filesystem_scanner_classes import *


class BaseCachedFileBrowser(BaseListManager):
    previous_folder_scan: str

    def get_selected_path(self):
        if hasattr(self, "selected_item") and hasattr(self.selected_item, "name"):
            return self.selected_item.name

        return None

    def refresh_folders(self, root_path, ui_list: UIList_BaseContent = None):
        global FiLESYSYTEM_SCANNER  # noqa: PLW0602

        if ui_list:
            self.UIlist_content = ui_list

        if not type(root_path) is str:
            return

        if len(root_path) < 10:
            return

        # All work will be done by
        self.scanner = FiLESYSYTEM_SCANNER.get_scanner(root_path)

        # Get references to the correct trees and flatlists
        self.scanner.update_display_flatlist(self)

    def reload_folders(self, root_path):
        """Clear cache and restart scan"""
        global FiLESYSYTEM_SCANNER  # noqa: PLW0602

        self.scanner = FiLESYSYTEM_SCANNER.refresh_scan(root_path)


class FileBrowser(BaseFileBrowser):
    folder_tree = []
    folder_flatlist: list[FileTreeNode] = []
    old_daz_locations = ""
    old_character = ""
    old_daz_filetype = ""
    # Define CollectionProperty on Scene (during registration)

    root_path = ""

    source_type = None

    def __init__(
        self, index_change_method: Callable[[any, any, int], int] | None = None
    ):
        self._index_change_method = index_change_method
        self.display_contentList = []

    def set_selected_index(self,selected_item_index):
        self.UIlist_content.selected_item_index=selected_item_index

    def get_folder_flatlist(self):
        return self.folder_flatlist

    def find_file_node(self, path):

        flatlist = self.get_folder_flatlist()

        for item in flatlist:
            if item.path == path:
                return item


class DazFileBrowser(BaseFileBrowser):
    old_daz_locations = ""
    old_daz_characters = ""
    old_daz_filetype = ""
    # Define CollectionProperty on Scene (during registration)
    root_path = ""
    scanner: DirectoryScanner

    daz_folders = DazFolderEnums
    daz_filetype: str
    daz_character: str

    selected_files: list[str]
    source_type = "daz"
    _rootpath_getter_method: Callable[[any], str]
    folder_tree = []
    folder_flatlist: list[FileTreeNode] = []

    def set_dazfolders_enums_reference(self, enums):
        self.daz_folders = enums

    def draw_daz_folder_dropdowns(self,context, layout):
        draw_daz_folder_dropdowns(context, layout, self)

    def get_item_related_daz_folders(self, context):
        if not hasattr(self, "daz_folders"):
            return

        def register():
            varname = self.daz_folders
            daz_folders = getattr(context.scene, varname)
            if daz_folders:
                self.daz_folders = getattr(context.scene, self.daz_folders)

                if hasattr(self,"daz_filetype") and enum_has_id(GENESIS_ITEM_TYPES,self.daz_filetype):
                    self.daz_folders.daz_filetype = self.daz_filetype
                if hasattr(self,"daz_character") and enum_has_id(GENESIS_VERSION_TYPE,self.daz_character):
                    self.daz_folders.daz_characters = self.daz_character

        if isinstance(self.daz_folders, str):
            bpy.app.timers.register(lambda: register(), first_interval=0)
            return None

        return self.daz_folders

    def get_selected_DAZ_dir(self, context):
        self.get_item_related_daz_folders(context)
        root_path = self.daz_folders.daz_locations
        daz_folders = self.daz_folders
        # Ensure trailing separator so Blender opens INSIDE the folder rather than selecting it
        if root_path:
            if "people" in daz_folders.daz_characters.lower():
                return os.path.join(
                    root_path, daz_folders.daz_characters, daz_folders.daz_filetype, ""
                )

            return os.path.join(root_path, daz_folders.daz_characters, "")
        else:
            return None

    def get_selected_path(self):

        selected_item =self.get_selected_item()
        if selected_item and hasattr(selected_item, "name"):
            return selected_item.name

        return None

    def __init__(
        self, index_change_method: Callable[[any, any, int], int] | None = None
    ):
        self._index_change_method = index_change_method
        self.display_contentList = []
        self.previous_folder_scan = ""
        self.selected_files = ""
        self.daz_filetype = ""

    def get_folder_flatlist(self):
        return self.folder_flatlist

    def find_file_node(self, path):

        flatlist = self.get_folder_flatlist()

        for item in flatlist:
            if item.path == path:
                return item

    def get_files(self, directory):
        files_folders = self.scanner.read_dir(directory)

        return files_folders.files

    def set_character_from_object(self, mesh_obj):
        character_dir = get_daz_folder(mesh_obj)

        def deferred():
            self.daz_character = character_dir

            if not isinstance(self.daz_folders, str):
                self.daz_folders.daz_characters = character_dir

        if character_dir:
            defer_action(deferred)

            return True

        return False

    def set_default_to_poses_dir(self):
        self.daz_filetype = "Poses"

    def set_default_to_clothing_dir(self):
        self.daz_filetype = "Clothing"


def update_filebrowser_directory(context, obj: DazFileBrowser, selectedObj):

    # Find the target File Browser area in the current window
    for area in context.screen.areas:
        if area.type == "FILE_BROWSER":
            set_file_browser_directory(area, obj.get_selected_path())
            break

DAZ_BROWSER: DazFileBrowser = DazFileBrowser(update_filebrowser_directory)
DAZ_POSE_BROWSER: DazFileBrowser = DazFileBrowser(update_filebrowser_directory)
DAZ_CLOTHING_BROWSER: DazFileBrowser = DazFileBrowser(update_filebrowser_directory)
USER_FILES_BROWSER: FileBrowser = FileBrowser()
MORPH_FILES_BROWSER: FileBrowser = FileBrowser()

classes = (
    FileTreeNodeForUI,
    DazFolderEnums,
    UIList_BaseContent,
)

def draw_daz_folder_dropdowns(context, layout, daz_filebrowser: DazFileBrowser):
    daz_folders = daz_filebrowser.get_item_related_daz_folders(context)

    if not daz_folders:
        return

    # Change?
    if (
        daz_filebrowser.old_daz_characters != daz_folders.daz_characters
        or daz_filebrowser.old_daz_filetype != daz_folders.daz_filetype
        or daz_filebrowser.old_daz_locations != daz_folders.daz_locations
    ):
        daz_filebrowser.old_daz_characters = daz_folders.daz_characters
        daz_filebrowser.old_daz_filetype = daz_folders.daz_filetype
        daz_filebrowser.old_daz_locations = daz_folders.daz_locations
        # eDefer to timer so we can set value

        browser_root_dir = daz_filebrowser.get_selected_DAZ_dir(context)

        bpy.app.timers.register(
            lambda c=context: daz_filebrowser.refresh_folders(
                browser_root_dir, ui_list=context.scene.daz_folder_content
            ),
            first_interval=0.5,
        )

    layout.label(text="This uses the DAZ Importer plugin")
    op = layout.operator("wm.url_open", text="Visit DAZ Importer site", icon="URL")
    op.url = "https://diffeomorphic.blogspot.com/"

    layout.label(text="Load DAZ item(s)")
    layout.prop(daz_folders, "daz_locations", text="From")
    layout.prop(daz_folders, "daz_characters", text="Object type")
    if daz_folders.daz_characters and "people" in daz_folders.daz_characters.lower():
        layout.prop(daz_folders, "daz_filetype", text="File type")


def register_file_browaer_data_models():
    for cls in classes:
        register_class(cls)

    DAZ_POSE_BROWSER.set_UIlistcontent_reference("daz_pose_folder_content")
    DAZ_POSE_BROWSER.set_dazfolders_enums_reference("daz_pose_folder_enums")
    DAZ_POSE_BROWSER.set_default_to_poses_dir()

    DAZ_BROWSER.set_dazfolders_enums_reference("daz_folder_enums")
    DAZ_BROWSER.set_UIlistcontent_reference("daz_folder_content")

    DAZ_CLOTHING_BROWSER.set_UIlistcontent_reference("daz_clothing_folder_content")
    DAZ_CLOTHING_BROWSER.set_dazfolders_enums_reference("daz_clothing_folder_enums")
    DAZ_CLOTHING_BROWSER.set_default_to_clothing_dir()

    # USER CONTENT
    MORPH_FILES_BROWSER.set_UIlistcontent_reference("morph_folder_content")
    USER_FILES_BROWSER.set_UIlistcontent_reference("user_folder_content")

    # UI listcontent and daz folder enums
    bpy.types.Scene.daz_folder_enums = bpy.props.PointerProperty(type=DazFolderEnums)
    bpy.types.Scene.daz_pose_folder_enums = bpy.props.PointerProperty(
        type=DazFolderEnums
    )
    bpy.types.Scene.daz_clothing_folder_enums = bpy.props.PointerProperty(
        type=DazFolderEnums
    )
    bpy.types.Scene.daz_folder_content = bpy.props.PointerProperty(
        type=UIList_BaseContent
    )
    bpy.types.Scene.daz_clothing_folder_content = bpy.props.PointerProperty(
        type=UIList_BaseContent
    )
    bpy.types.Scene.daz_pose_folder_content = bpy.props.PointerProperty(
        type=UIList_BaseContent
    )
    bpy.types.Scene.user_folder_content = bpy.props.PointerProperty(
        type=UIList_BaseContent
    )
    bpy.types.Scene.morph_folder_content = bpy.props.PointerProperty(
        type=UIList_BaseContent
    )
    print("Registered: register_file_browaer_data_models")



def unregister_file_browaer_data_models():
    for cls in reversed(classes):
        unregister_class(cls)

    del bpy.types.Scene.daz_folder_enums
    del bpy.types.Scene.daz_pose_folder_enums
    del bpy.types.Scene.daz_clothing_folder_enums
    del bpy.types.Scene.daz_folder_content
    del bpy.types.Scene.daz_clothing_folder_content
    del bpy.types.Scene.daz_pose_folder_content
    del bpy.types.Scene.user_folder_content
    del bpy.types.Scene.morph_folder_content
