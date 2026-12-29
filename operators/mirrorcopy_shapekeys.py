import bpy
from ..memory import *
from ..utils import *
from ..utils.shapekey_flipping import *
from ..utils.shapekey_flipping import *

class OBJECT_OT_mirrorcopy_shapekeys(bpy.types.Operator):
    bl_idname = 'object.mirrorcopy_shapekeys'
    bl_label = "Mirrorcopy selected shape key(s)"
    bl_description = ""
    bl_options = {'REGISTER', 'UNDO'}
    
    index: bpy.props.IntProperty(options={'HIDDEN'})
    select: bpy.props.BoolProperty(options={'HIDDEN'})

    use_default_copy_replace_to_folder=False
    
    @classmethod
    def poll(cls, context):
        shapekey=get_active_shapekey(context)
        is_swappable = is_swappable_shapekey_name(shapekey.name) if shapekey else False
        return context.object and context.object.data.shape_keys and is_swappable
    
    def execute(self, context):

        cc = context.object.data.shape_keys.shape_keys_tools.copy_customization

        replacecopies=cc.replacecopies
        add_to_copies_folder=cc.add_to_copies_folder

        if self.use_default_copy_replace_to_folder:
            replacecopies=True
            add_to_copies_folder=True

        copy_mirror_topology(self,context, add_to_copies_folder, replacecopies)

        tree.update(clearSelections=False)

        return {'FINISHED'}


