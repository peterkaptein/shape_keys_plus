
import bpy

def context_override(mesh_obj):
    override = bpy.context.copy()
    override["active_object"] = mesh_obj
    override["object"] = mesh_obj
    override["selected_objects"] = [mesh_obj]
    
    return bpy.context.temp_override(**override)
