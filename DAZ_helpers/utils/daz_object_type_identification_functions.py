


def target_is_armature(target):
    """
    Check if a driver variable target's id is an armature object.
    
    :param target: A DriverTarget (e.g., var.targets[0])
    :return: True if the target's id is an armature Object, False otherwise.
    """
    if target is None or target.id is None:
        return False
    return target.id.type == 'ARMATURE'

def target_is_mesh(target):
    """
    Check if a driver variable target's id is an armature object.
    
    :param target: A DriverTarget (e.g., var.targets[0])
    :return: True if the target's id is an armature Object, False otherwise.
    """
    if target is None or target.id is None:
        return False
    return target.id.type == 'MESH'


def identify_mesh_genesis_type(mesh_obj):
    #dump_daz_object_data(mesh_obj)
    """
    Safely extracts the Daz Generation Mesh Type from an object,
    handling both modern Diffeomorphic property groups and structural geometry fallbacks.
    """
    if not mesh_obj or mesh_obj.type != 'MESH':
        
        return None

    return identify_Genesis_type(mesh_obj)

def identify_Genesis_type(obj):
    if "daz_importer" not in obj:
        return None
    
    daz_importer_dict=obj["daz_importer"]

    if "DazFigure" not in daz_importer_dict:
        return None
    
    DazScene=daz_importer_dict.get("DazFigure")

    if "/people/genesis 9" in DazScene: 
        return "G9"
        
    g_type=""
    # Genesis generation
    if "/people/genesis 2" in DazScene:
        g_type= "G2"
        
    if "/people/genesis 3" in DazScene: 
        g_type= "G3"

    if "/people/genesis 8" in DazScene: 
        g_type= "G8"
        
    # Male / female
    if "female" in DazScene: 
        return f"{g_type}F"
    
    if "male" in DazScene: 
        return f"{g_type}M"
    
    return None

def get_daz_type(obj):
    if "daz_importer" not in obj:
        return None
    
    daz_importer_dict=obj["daz_importer"]

    if "DazFigure" not in daz_importer_dict:
        return None
    
    DazScene=daz_importer_dict.get("DazFigure").lower()

    if "genesis 9" in DazScene: 
        return "Genesis_9"
        
    g_type=""
    # Genesis generation
    if "genesis 2" in DazScene:
        g_type= "Genesis_2"
        
    if "genesis 3" in DazScene: 
        g_type= "Genesis_3"

    if "genesis 8" in DazScene: 
        g_type= "Genesis_8"
        
    # Male / female
    if "female" in DazScene: 
        return f"{g_type}_Female"
    
    if "male" in DazScene: 
        return f"{g_type}_Male"

    if "animal" in DazScene: 
        return "Animal"
    if "alien" in DazScene: 
        return "Alien"
    if "creature" in DazScene: 
        return "Creature"
    if "environment" in DazScene:
        return "Environment"
    if "prop" in DazScene:
            return "Prop"

    return None

def get_daz_folder(obj):
    if "daz_importer" not in obj:
        return None
    
    daz_importer_dict=obj["daz_importer"]

    if "DazFigure" not in daz_importer_dict:
        return None
    
    DazFigure=daz_importer_dict.get("DazFigure").lower()
    DazScene=daz_importer_dict.get("DazScene").lower()

    if "genesis 9" in DazFigure: 
        return "People/Genesis 9/"
        
    g_type=""
    # Genesis generation
    if "genesis 2" in DazFigure:
        g_type= "Genesis 2"
        
    if "genesis 3" in DazFigure: 
        g_type= "Genesis 3"

    if "genesis 8" in DazFigure: 
        g_type= "Genesis 8"
        
    # Male / female
    if "female" in DazFigure: 
        return f"People/{g_type} Female/"
    
    if "male" in DazFigure: 
        return f"People/{g_type} Male/"

    if "animal" in DazScene: 
        return "Animals/"
    if "alien" in DazScene: 
        return "Creatures/"
    if "creature" in DazScene: 
        return "Creatures/"
    if "environment" in DazScene:
        return "Environments/"
    if "prop" in DazScene:
            return "Props/"

    return None

def get_daz_base_type(obj):
    if "daz_importer" not in obj:
        return None
    
    daz_importer_dict=obj["daz_importer"]

    if "DazFigure" not in daz_importer_dict:
        return None
    
    DazScene=daz_importer_dict.get("DazFigure").lower()

    if "genesis 9" in DazScene: 
        return "Genesis_9"

    if "genesis 2" in DazScene:
        return "Genesis_2"
        
    if "genesis 3" in DazScene: 
        return "Genesis_3"

    if "genesis 8" in DazScene: 
        return "Genesis_8"
        
    return None

def is_wearable_object(obj):
    if "daz_importer" not in obj:
        return None
    
    daz_importer_dict=obj["daz_importer"]

    if "DazScene" not in daz_importer_dict:
        return None
    
    DazScene=daz_importer_dict.get("DazScene").lower()

    if not "people" in DazScene: 
        # not a clothing or other type of item
        return None

    if "/clothing" in DazScene: 
        return "clothing"
        
    if "/hair" in DazScene: 
        return "hair"
    
    if "/prop" in DazScene: 
        return "prop"
    
    if "/accessory" in DazScene: 
        return "accessory"
    
    return None


def filter_only_meshes(self, object):
    return object.type == 'MESH'
