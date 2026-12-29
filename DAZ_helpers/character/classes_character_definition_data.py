from dataclasses import dataclass

import bpy  # type: ignore
from bpy.props import FloatProperty, PointerProperty

from .character_armature_functions import (
    setBodyLength,
    setBodyShape,
)


def check_has_vars(obj):
    return obj.get("skin_type")


class character_settings(bpy.types.PropertyGroup):
    skin_type: bpy.props.EnumProperty(
        name="Skin type",
        items=[
            ("1", "European pale", "Half speed",1),
            ("2", "African", "Normal speed",2),
            ("3", "Asian", "Double speed",3),
            ("4", "Mediteranian", "Double speed",4),
        ],
        default="1"
    ) # type: ignore
    JCM_val_ArmThickness: bpy.props.FloatProperty(
        name="Arm thickness",
        default=.2,
        min=0,
        max=2
    ) # type: ignore
    JCM_val_LegThickness:bpy.props.FloatProperty(
        name="Leg thickness",
        default=.2,
        min=0,
        max=2
    ) # type: ignore
    skin_dark_light: bpy.props.FloatProperty(
        name="Arm thickness",
        default=.2,
        min=0,
        max=2
    ) # type: ignore
    NM_strength:bpy.props.FloatProperty(
        name="Normal map strength",
        default=1
    ) # type: ignore
    NM_skin_detail:bpy.props.FloatProperty(
        name="Skin detail",
        default=.2,
        min=0,
        max=2
    ) # type: ignore
    NM_bodybuilder_details:bpy.props.FloatProperty(
        name="Body buikder details",
        default=.2,
        min=0,
        max=2
    ) # type: ignore
    HD_muscles:bpy.props.BoolProperty(
        name="Show HD muscles",
        default=False
    ) # type: ignore
    HD_muscles_strenght:bpy.props.FloatProperty(
        name="HD muscle-strength",
        default=.2,
        min=0,
        max=2
    ) # type: ignore


    ARM_heightMeters: FloatProperty(
        name="Height (meters)",
        update=setBodyLength,
        description=":",
        default=1.7,
        
        min=.2,
        max=4
        ) # type: ignore

    ARM_headScale: FloatProperty(
        name="Relative head size",
        description=":",
        update=setBodyLength,
        default=1,
        min=.2,
        
 
        ) # type: ignore
    ARM_neckRelHeight: FloatProperty(
        name="Relative neck lenght",
        description=":",
        update=setBodyLength,
        default=1,
       
        min=.2,

        )   # type: ignore 

    
     
    ARM_relPelvisHeight: FloatProperty(
        name="Relative pelvis width",
        description=":",
        update=setBodyLength,
        default=1,
        
        )  # type: ignore
    ARM_relLegHeight: FloatProperty(
        name="Relative leg length",
        description=":",
        update=setBodyLength,
        default=1,
        

        )  # type: ignore
    ARM_relArmLength: FloatProperty(
        name="Relative arm length",
        description=":",
        update=setBodyLength,
        default=1,
        
        )  # type: ignore
    
    ARM_relChestHeight: FloatProperty(
        name="Extra chest height",
        description=":",
        update=setBodyLength,
        default=1,
      

        ) # type: ignore  
    #BODY SHAPE  
    ARM_neckRelWidth: FloatProperty(
        name="Extra neck width",
        description=":",
        update=setBodyShape,
        default=1,
        
        min=-9.5,
        )   # type: ignore 
        
    ARM_relWidth: FloatProperty(
        name="Exta width",
        description=":",
        update=setBodyShape,
        default=1,
       
        ) # type: ignore
        
    ARM_legThickness: FloatProperty(
        name="Extra leg thickness",
        description=":",
        update=setBodyShape,
        default=1,
        
        min=0,
        max=4
        )  # type: ignore 
    ARM_armThickness: FloatProperty(
        name="Arm thickness",
        description=":",
        update=setBodyShape,
        default=1,
        step=.1,

        )  # type: ignore 
    ARM_wristThickness: FloatProperty(
        name="Wrist thickness",
        description=":",
        update=setBodyShape,
        default=1,
        step=.1,

        )  # type: ignore
    ARM_relCollarLength: FloatProperty(
        name="Shoulder width",
        description=":",
        update=setBodyShape,
        
        default=1,
        )  # type: ignore
          
    ARM_shoulderThickness: FloatProperty(
        name="Shoulder thickness",
        description=":",
        update=setBodyShape,
        default=1,
        
       
        )  # type: ignore 
    ARM_relPelvisWidth: FloatProperty(
        name="Pelvis width",
        description=":",
        update=setBodyShape,
        default=1,
        

        )  # type: ignore
    
    ARM_pectWidth: FloatProperty(
        name="Pect width",
        description=":",
        update=setBodyShape,
        default=1,
        step=.1,
        )  # type: ignore 
    ARM_pectLength: FloatProperty(
        name="Pect height",
        description=":",
        update=setBodyShape,
        default=1,
        
        )  # type: ignore 
    ARM_pectDepth: FloatProperty(
        name="Pect depth",
        description=":",
        update=setBodyShape,
        default=1,
        )   # type: ignore 
    ARM_pectY: FloatProperty(
        name="Pect in/out",
        description=":",
        update=setBodyShape,
        default=0,
        min=-15,
        max=15
        )   # type: ignore
    ARM_pectX: FloatProperty(
        name="Pect left/right",
        description=":",
        update=setBodyShape,
        default=0,
        min=-15,
        max=15
        )   # type: ignore 
    ARM_pectZ: FloatProperty(
        name="Pect up/down",
        description=":",
        update=setBodyShape,
        default=0,
        min=-15,
        max=15
        )  # type: ignore
    ARM_penisShaftThickness: FloatProperty(
        name="Shaft thickness",
        description=":",
        update=setBodyShape,
        default=1,
        min=-15,
        max=15
        )  # type: ignore
    ARM_penisShaftLength: FloatProperty(
        name="Shaft length",
        description=":",
        update=setBodyShape,
        default=1,
        min=.1,
        max=4
        )   # type: ignore 
    ARM_dickheadSize: FloatProperty(
        name="Dickehad size",
        description=":",
        update=setBodyShape,
        default=1,
        min=.1,
        max=4
        )  # type: ignore  
   
    ARM_handLength: FloatProperty(
        name="Hand length",
        description=":",
        update=setBodyShape,
        default=1,
        min=.1,
        max=4
        )   # type: ignore 
    ARM_fingerWidth: FloatProperty(
        name="Fingers width",
        description=":",
        update=setBodyShape,
        default=1,
        min=.1,
        max=4
        )   # type: ignore


def register_character_settings_data():
    bpy.types.Armature.g8_body_settings = PointerProperty(type=character_settings)