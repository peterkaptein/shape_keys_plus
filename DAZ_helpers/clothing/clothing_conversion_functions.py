from ..models.models_conversion_data import *
from ..utils.daz_object_type_identification_functions import *


def get_conversion_shapekey(mesh_obj):
    type=identify_mesh_genesis_type(mesh_obj)
    
    if type in DAZ_CLONE_MAP:
        return DAZ_CLONE_MAP[type]

    return None
