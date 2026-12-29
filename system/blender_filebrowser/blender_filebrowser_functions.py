import os
from pathlib import Path

import bpy  # type: ignore


def get_file_browser_selected_dir():
    area = bpy.context.area
    if area and area.type == "FILE_BROWSER":
        params = area.spaces.active.params
        # params.directory is bytes, needs decoding and path conversion
        return Path(bpy.path.abspath(params.directory.decode("utf-8")))


def get_open_file_browser_dir(context=None) -> str | None:
    if context is None:
        context = bpy.context

    for area in context.screen.areas:
        if area.type == "FILE_BROWSER":
            space = area.spaces.active
            if space and space.params:
                # space.params.directory is stored as bytes in Blender's RNA
                raw_dir = space.params.directory
                folder = (
                    os.fsdecode(raw_dir) if isinstance(raw_dir, bytes) else str(raw_dir)
                )
                return bpy.path.abspath(folder)
    return None


def set_file_browser_directory(area, directory_path):
    """
    Set the directory of the File Browser area.
    :param area: The target File Browser bpy.types.Area object
    :param directory_path: The folder path selected from the UIList (str)
    """
    if not area or area.type != "FILE_BROWSER":
        return False

    # Get the File Browser's space
    space = area.spaces.active
    if not space or space.type != "FILE_BROWSER":
        return False

    # Critical: params may be None (especially newly created areas), requiring delayed setting
    if space.params is None:

        def delayed_set():
            # Re-fetch space, since the original reference may have become invalid
            current_space = area.spaces.active
            if current_space and current_space.type == "FILE_BROWSER":
                # directory property is of bytes type [citation:7]
                current_space.params.directory = directory_path.encode("utf-8")
            return  # Returning None means execute only once

        # Set after 0.1 seconds to wait for the File Browser to initialize
        bpy.app.timers.register(delayed_set, first_interval=0.1)
    else:
        # params already exist, set directly
        space.params.directory = directory_path.encode("utf-8")

    if space.params is None:

        def delayed_set():
            current_space = area.spaces.active
            if current_space and current_space.type == "FILE_BROWSER":
                apply_settings(current_space.params)
            return None

        bpy.app.timers.register(delayed_set, first_interval=0.1)
        return True
    else:
        return apply_settings(space.params)

def apply_settings(params):
    if params is None:
        return False

    # Switch to thumbnail display mode
    # In modern Blender (3.0+), the enum value is 'THUMBNAIL'
    params.display_type = "THUMBNAIL"
    # Enable filtering and restrict to image files
    params.use_filter = True
    params.use_filter_image = True
    # Optionally, also hide non-image file categories explicitly
    params.use_filter_folder = False  # hide folders if desired
    return True


def deselect_all_in_file_browser(context=None):
    if context is None:
        context = bpy.context

    for area in context.screen.areas:
        if area.type == "FILE_BROWSER":
            # Target the main file listing region ('WINDOW')
            region = next((r for r in area.regions if r.type == "WINDOW"), None)
            if region is not None:
                with context.temp_override(area=area, region=region):
                    bpy.ops.file.select_all(action="DESELECT")

                # Optional: also clear the active filename text box at the bottom
                space = area.spaces.active
                if space and space.params:
                    space.params.filename = ""

                area.tag_redraw()
                return True
    return False
