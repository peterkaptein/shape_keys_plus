import bpy

from ..utils.checks_functions import is_image
from ..utils.daz_object_type_identification_functions import get_daz_type
from ..utils.selected_object_functions import get_selected_mesh
from ..utils.user_file_context_functions import (
    get_selected_object_context_dir,
)
from .file_browser_classes import (
    DAZ_BROWSER,
    DAZ_CLOTHING_BROWSER,
    DAZ_POSE_BROWSER,
    MORPH_FILES_BROWSER,
    USER_FILES_BROWSER,
    DazFileBrowser,
    FileBrowser,
)
from .filesystem_base_classes import (
    display_image,
)


def draw_filebrowser_user_files(context, layout, file_browser: FileBrowser):

    if not file_browser.is_initialized(context):
        return

    selected_mesh = get_selected_mesh()

    mesh_type = get_daz_type(selected_mesh)

    layout.label(text=f"Mesh type: '{mesh_type}'")

    root_dir = get_selected_object_context_dir()
    file_browser.initialize_root_dir(root_dir)

    file_browser.draw_filebrowser(context, layout)


def draw_filebrowser_morph_files(context, layout, file_browser: FileBrowser):

    if not file_browser.is_initialized(context):
        return

    root_dir = file_browser.UIlist_content.user_string
    file_browser.initialize_root_dir(root_dir)

    layout.prop(file_browser.UIlist_content, "user_string", text="Directory")

    file_browser.draw_filebrowser(context, layout)

    if hasattr(file_browser, "selected_item") and is_image(
        file_browser.selected_item.name
    ):
        display_image(file_browser.selected_item.name, layout, scale=8)

    file_browser.draw_imagebrowser(context, layout)


def draw_DAZ_filebrowser(context, layout, daz_filebrowser: DazFileBrowser):

    if not daz_filebrowser.is_initialized(context):
        return

    daz_filebrowser.draw_daz_folder_dropdowns(context, layout)
    daz_filebrowser.draw_filebrowser(context, layout)
    daz_filebrowser.draw_imagebrowser(context, layout)

def draw_DAZ_poses_filebrowser(context, layout, daz_filebrowser: DazFileBrowser):

    if not daz_filebrowser.is_initialized(context):
        return

    selected_daz_obj = get_selected_mesh()
    is_daz_obj = daz_filebrowser.set_character_from_object(selected_daz_obj)

    if not is_daz_obj:
        layout.label(text="File browser is only for DAZ objects.")
        return
    
    daz_filebrowser.get_item_related_daz_folders(context)
    daz_filebrowser.draw_daz_folder_dropdowns(context, layout)
    daz_filebrowser.draw_filebrowser(context, layout)
    daz_filebrowser.draw_imagebrowser(context, layout)

def draw_DAZ_clothing_filebrowser(context, layout, daz_filebrowser: DazFileBrowser):

    if not daz_filebrowser.is_initialized(context):
        return

    selected_daz_obj = get_selected_mesh()
    is_daz_obj = daz_filebrowser.set_character_from_object(selected_daz_obj)

    if not is_daz_obj:
        layout.label(text="File browser is only for DAZ objects.")
        return

    daz_filebrowser.get_item_related_daz_folders(context)
    daz_filebrowser.draw_daz_folder_dropdowns(context, layout)
    daz_filebrowser.draw_filebrowser(context, layout)
    daz_filebrowser.draw_imagebrowser(context, layout)



def register_file_browser_functions():
    DAZ_CLOTHING_BROWSER.set_drawmethod(draw_DAZ_clothing_filebrowser)
    DAZ_BROWSER.set_drawmethod(draw_DAZ_filebrowser)
    DAZ_POSE_BROWSER.set_drawmethod(draw_DAZ_poses_filebrowser)
    MORPH_FILES_BROWSER.set_drawmethod(draw_filebrowser_morph_files)
    USER_FILES_BROWSER.set_drawmethod(draw_filebrowser_user_files)
