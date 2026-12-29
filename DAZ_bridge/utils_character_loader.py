from .DAZ_diffemorphic import *

class morph_data():
    path:str # the link to the morph "/home/peterkaptein/mnt/Library/3d/daz 3d/studio/my library/data/daz 3d/genesis 8/male/morphs/alessandro_am/chimpanzee 8/chimpanzee8-slenderface.dsf",
    morphset:str # "Baked", otherwise
    text: str # label in DAZ panel "PHMEyelashesCurl"
    category: str # "Shapes" DAZ Loade morph category
    bodypart: str # "BAKED"

    def __init__(self,morph_data_dict):
        self.path=morph_data_dict["name"]
        self.morphset=morph_data_dict["morphset"]
        self.text=morph_data_dict["text"]

def load_DUF_character_and_JCM_morphs(mesh_obj):
    path=["daz_importer","DazMorphUrls"]
    DazMorphUrls=mesh_obj["daz_importer"]["DazMorphUrls"]

    for item in DazMorphUrls:
        load_daz_morphs(None,item["name"])

    