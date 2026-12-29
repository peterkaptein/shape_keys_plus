import bpy

from ...system.utils.blender_refresh_functions import *
from .checks_functions import *


def get_selected_mesh():
    return getGenesisMesh()


def getGenesisMesh():
    if scene_has_my_target_mesh():
        return bpy.context.scene.my_target_mesh

    return bpy.context.object

def scene_has_my_target_mesh():
    return hasattr(bpy.context.scene,"my_target_mesh") and bpy.context.scene.my_target_mesh



def get_armature():
    obj=getGenesisMesh()

    if not obj: return None

    if obj and is_armature(obj):
        return obj

    return obj.parent
    
def getClothingMeshes():
    source=get_selected_mesh()
    selected_meshes = [obj for obj in bpy.context.selected_objects if obj.type == 'MESH' and obj.name!=source.name]
    
    if not selected_meshes:
        # print("Error: No mesh objects selected.")
        return []
    
    return selected_meshes



def make_active(obj):

    prev_active=bpy.context.view_layer.objects.active

    if not obj:
        return prev_active
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    obj.update_tag()

    recalculate_meshes()

    return prev_active