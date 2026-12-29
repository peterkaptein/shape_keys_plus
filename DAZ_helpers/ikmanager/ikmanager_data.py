
import bpy  # type: ignore

from ..utils.selected_object_functions import get_armature


def update_bone_list_index(self, context):
    arm = get_armature()
    if not arm or arm.type != 'ARMATURE':
        return
    idx = self.bone_list_index
    if 0 <= idx < len(self.bone_list):
        bone_name = self.bone_list[idx].name
        pose_bone = arm.pose.bones.get(bone_name)
        if pose_bone:
            arm.data.bones.active = pose_bone.bone

def build_bone_list(armature_obj):
    """Fill scene.bone_list with all bone names from the given armature."""
    scene = bpy.context.scene
    scene.bone_list.clear()
    visited=[]

    def visit(bone, depth=0):
        if bone.name in visited:
            return
        
        item = scene.bone_list.add()
        item.name = bone.name
        item.depth= depth
        visited.append(bone.name)

        # Dive deeper
        for child in bone.children:
            visit(child, depth+1)

    if armature_obj and armature_obj.type == 'ARMATURE':
        for bone in armature_obj.data.bones:
            if bone.parent is None:
                # only root node
                visit(bone)
            
    scene.bone_list_index = 0
