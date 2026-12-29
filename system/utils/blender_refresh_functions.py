import bpy

def update_scene(obj):
    if not obj:
        return
    
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    obj.update_tag()

def recalculate_meshes():
    # FORCE Blender to calculate the Surface Deform movement
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    bpy.context.view_layer.update()
  
