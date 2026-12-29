


from ..models.models_conversion_data import CLOTHING_ARMATURE_STANCE
from ..utils.checks_functions import is_armature, is_character_armature
from ..utils.daz_object_type_identification_functions import (
    identify_mesh_genesis_type,
    is_wearable_object,
)


def pose_clothing_armature(clothing_mesh):

    if not clothing_mesh or is_armature(clothing_mesh) or not is_wearable_object(clothing_mesh):
        return
    
    type=identify_mesh_genesis_type(clothing_mesh)

    if type not in CLOTHING_ARMATURE_STANCE:
        daz_importer_dict=clothing_mesh["daz_importer"]
        DazScene=""
        if "DazScene" in daz_importer_dict:
            DazScene=daz_importer_dict.get("DazScene")  
        print("Object of type ",clothing_mesh.type,"named",clothing_mesh.name,"cannot be handled pose_clothing_armature",DazScene)
        return
    
    posingdata=CLOTHING_ARMATURE_STANCE[type]
    
    armature_obj=None
    
    if clothing_mesh.parent and clothing_mesh.parent.type == 'ARMATURE':
        armature_obj = clothing_mesh.parent
    else:
        return
    
    if is_character_armature(armature_obj):
        # Already bound, no action needed
        return
    
        
    # 3. Clear existing pose rotations first to establish a clean base
    for pbone in armature_obj.pose.bones:
        pbone.rotation_mode = 'XYZ'  # Standardize rotation space
        pbone.rotation_euler = (0.0, 0.0, 0.0)
        # 4. Apply the hardcoded math constraints
    
    if posingdata:
        for bone_name, rotation_values in posingdata.items():
            if bone_name in armature_obj.pose.bones:
                pbone = armature_obj.pose.bones.get(bone_name)
                if pbone:
                    pbone.rotation_euler = rotation_values
                    print(f"Set {bone_name} rotation to: {rotation_values}")
                else:
                    print(f"Warning: Bone '{bone_name}' not found on this armature.")
        
