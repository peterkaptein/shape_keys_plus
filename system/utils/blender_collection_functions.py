
import bpy  # type: ignore

from ...DAZ_helpers.utils.selected_object_functions import *


def get_selected_item_parent_collection(mesh_obj=None):
    selected=mesh_obj or getGenesisMesh()

    return next(iter(selected.users_collection))


def get_parent_collection_name(obj):

    collections = obj.users_collection

    # Usually only need the first collection
    if collections:
        return collections[0].name

    return obj.name

def add_object_to_collection(obj,target_collection ):
    # Remove from old
    for col in list(obj.users_collection):
            if col != target_collection:
                col.objects.unlink(obj)
                
    # Safely link to the target collection if it isn't already inside
    if obj.name not in target_collection.objects:
        target_collection.objects.link(obj)

def ensure_nested_collection(obj,path, create_missing=True):

    parent=None
    if obj and obj.users_collection:
        parent = obj.users_collection[0]

    if not parent:
        return None
    
    if not path:
        return parent

    for name in path:
        if not name: return parent # we also input none-items
        # 1) Exact match first (cheap and unambiguous)
        child = parent.children.get(name)

        # 2) Fallback: match ignoring the '.NNN' suffix
        if child is None:
            for candidate in parent.children:
                if name in candidate.name:
                    child = candidate
                    break

        # 3) Create if still missing
        if child is None:
            if not create_missing:
                return None
            child = bpy.data.collections.new(name)
            parent.children.link(child)

        parent = child

    return parent

