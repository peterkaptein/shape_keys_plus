import os

import bpy  # type: ignore

from ...properties import MY_ADDON_DIR


def append_collection_from_blend(
    blend_filepath: str,
    collection_name: str,
) -> bpy.types.Collection | None:
    """Append an entire collection (including all its objects and hierarchy) from a .blend file."""

    blend_filepath = os.path.join(MY_ADDON_DIR,blend_filepath)
    
    bpy.path.abspath(blend_filepath)

    with bpy.data.libraries.load(blend_filepath, link=False) as (data_from, data_to):
        if collection_name not in data_from.collections:
            return None
        data_to.collections = [collection_name]

    appended_col = data_to.collections
    if appended_col is not None:
        bpy.context.scene.collection.children.link(appended_col)

    return appended_col


