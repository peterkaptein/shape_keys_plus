import bpy

from ..utils.selected_object_functions import get_armature

inherit_noScale='NONE'
inherit_Aligned='ALIGNED'

def get_character_settings():
    source = get_armature()
    if not source:
        return

    return source.data.g8_body_settings
    
        

def setBodyShape(x,y):
    settings =  get_character_settings()
    if not settings: return

    armature=get_armature()
    
    bones=armature.pose.bones
    
    set_armature_inharit_scale()
    set_all_bones_euler_xyz()
    
    relHeight=getRelHeight(settings.ARM_heightMeters)
    relWidth=settings.ARM_relWidth
    
    # Neck
    neckRelWidth=relWidth*settings.ARM_neckRelWidth
    neckRelHeight=getScaleY(bones['neckLower'])
    bones['neckLower'].scale=(neckRelWidth,neckRelHeight,neckRelWidth)
    
    # Shoulders
    relCollWidth=relWidth * settings.ARM_armThickness * settings.ARM_shoulderThickness
    relCollarLength=settings.ARM_relCollarLength
    bones['lCollar'].scale=(relCollWidth,relCollarLength,relCollWidth)
    bones['rCollar'].scale=(relCollWidth,relCollarLength,relCollWidth)
    
    # Pecks
    pectWidth=relWidth * settings.ARM_pectWidth
    pectLength=relWidth * settings.ARM_pectLength
    pectDepth=relWidth * settings.ARM_pectDepth
    bones['lPectoral'].scale=(pectWidth,pectDepth,pectLength)
    bones['rPectoral'].scale=(pectWidth,pectDepth,pectLength)
    #bones['lPectoral'].rotation_euler=(settings.ARM_pectUDAngle/50,0,settings.ARM_rPectRightLeftAngle/50)
    #bones['rPectoral'].rotation_euler=(settings.ARM_pectUDAngle/50,0,settings.ARM_lPectRightLeftAngle/50)
    
    # Location: Convert values to centimeters
    # pectX=centimeters(settings.ARM_pectX)
    # pectY=centimeters(settings.ARM_pectY)
    # pectZ=centimeters(settings.ARM_pectZ)
    # bones['lPectoral'].location=(pectX,pectY,pectZ)
    # bones['rPectoral'].location=(pectX,pectY,pectZ)

    # Arms
    relArmLength= getScaleY(bones['lShldrBend'])
    armThickness=relWidth*settings.ARM_armThickness
    bones['lShldrBend'].scale=(armThickness,relArmLength,armThickness)
    bones['rShldrBend'].scale=(armThickness,relArmLength,armThickness)
    
    relArmLength= getScaleY(bones['lForearmTwist'])
    armThickness=relWidth*settings.ARM_wristThickness
    bones['lForearmTwist'].scale=(armThickness,relArmLength,armThickness)
    bones['rForearmTwist'].scale=(armThickness,relArmLength,armThickness)
    
    # Hip/pelvis
    hipHeight=getScaleY(bones['abdomenLower'])
    hipWidth=settings.ARM_relWidth
    bones['abdomenLower'].scale=(relWidth,hipHeight,relWidth)
    
    # Hand Fingers
    fingers=["rIndex1","rMid1","rRing1","rPinky1","rThumb2","lIndex1","lMid1","lRing1","lPinky1","lThumb2"]

    fingerWidth=settings.ARM_fingerWidth
    for finger in fingers:
        bones[finger].scale=(fingerWidth,1,fingerWidth)
        
    handLength=settings.ARM_handLength
    bones['rHand'].scale=(1,handLength,1)
    bones['lHand'].scale=(1,handLength,1)
    
    relPelvisHeight=getScaleY(bones['pelvis'])
    relPelvisWidth=relWidth * convertZerobased(settings.ARM_relPelvisWidth)
    bones['pelvis'].scale=(relPelvisWidth,relPelvisHeight,relPelvisWidth)
    

    relLegWidth=relWidth * convertZerobased(settings.ARM_legThickness)
    relLegHeight=getScaleY(bones['lThighBend'])
    bones['lThighBend'].scale=(relLegWidth,relLegHeight,relLegWidth)
    bones['rThighBend'].scale=(relLegWidth,relLegHeight,relLegWidth)  

    # Penis 
    if 'shaft1' in bones:
        penisShaftLength= convertZerobased(settings.ARM_penisShaftLength)
        shaftThickness=convertZerobased(settings.ARM_penisShaftThickness)
        dickheadSize=convertZerobased(settings.ARM_dickheadSize)
        bones['shaft1'].scale=(shaftThickness,penisShaftLength,shaftThickness)
        bones['shaft7'].scale=(dickheadSize,dickheadSize,dickheadSize)
 
import bpy


def set_all_bones_euler_xyz() -> int:

    armature = get_armature()
    """
    Set every pose bone's rotation mode to XYZ Euler.

    Args:
        armature:
            The armature object.
        convert:
            If True (default), convert the current rotation into the
            new Euler representation so the pose doesn't visibly change.
            If False, just switch the mode (which can jump the pose if
            the bone was previously in Quaternion or another Euler
            order).

    Returns:
        The number of pose bones changed.

    Notes:
        • Must be in Object or Pose mode — PoseBone doesn't exist in
          Edit Mode.
        • Works on the whole armature. To target a subset, pass the
          bone names through a wrapper (see below).
    """
    if armature is None or armature.type != 'ARMATURE':
        raise ValueError("armature must be an armature object")

    changed = 0
    for pbone in armature.pose.bones:
        if pbone.rotation_mode == 'XYZ':
            continue


        euler = pbone.rotation_euler.copy()
        if pbone.rotation_mode == 'QUATERNION':
            euler = pbone.rotation_quaternion.to_euler('XYZ')
        elif pbone.rotation_mode in {'AXIS_ANGLE'}:
            euler = pbone.rotation_axis_angle.to_euler('XYZ') \
                if hasattr(pbone.rotation_axis_angle, 'to_euler') else euler
        # Other Euler orders: rotation_euler is already the value,
        # just in a different order convention. Assigning it to XYZ
        # keeps the numeric values; the visual result may differ if
        # the order matters. This is Blender's own behavior when you
        # switch the dropdown, so we mirror it.
        pbone.rotation_euler = euler

        pbone.rotation_mode = 'XYZ'
        changed += 1

    return changed
# Inheritance
def set_armature_inharit_scale():
    armature = get_armature()

    if not armature: return

    bones=armature.pose.bones
        
    # Prepare all bones
    for poseBone in bones:
        bone = armature.data.bones.get(poseBone.name)
        if bone:
            bone.use_local_location=False

        poseBone.driver_remove('scale')
        if hasattr(poseBone.bone, "inherit_scale"):
            poseBone.bone.inherit_scale=inherit_Aligned 

    # All bones are set to inherit ALIGNED by default 
    noScale=["scrotum","shaft1","shaft7",'pelvis','lThighBend','rThighBend','lCollar','rCollar',
    'lShldrBend','rShldrBend','neckLower','head','abdomenLower','lPectoral','rPectoral',
    'lForearmTwist','rForearmTwist'
    ]
    
    for bone in noScale:
        if bone in bones:
            bones[bone].bone.inherit_scale=inherit_noScale



def setBodyLength(x,y):
    settings =  get_character_settings()
    if not settings: return

    set_armature_inharit_scale()
    set_all_bones_euler_xyz()
    
    print('START: Set body length and proportions and scale')
    armature=get_armature()
    bones=armature.pose.bones

    relHeight=getRelHeight(settings.ARM_heightMeters)

    # Scale
    neckRelWidth=getScaleX(bones['neckLower'])#convertZerobased(settings.ARM_neckRelWidth)
    neckRelHeight=relHeight*settings.ARM_neckRelHeight
    bones['neckLower'].scale=(neckRelWidth,neckRelHeight,neckRelWidth)

    
    bones['head'].scale=(settings.ARM_headScale,settings.ARM_headScale,settings.ARM_headScale)
    
    # Pelvis, hip
    relPelvisWidth=getScaleX(bones['pelvis']) # Keep other scale settings
    relPelvisHeight= relHeight * settings.ARM_relPelvisHeight
    bones['pelvis'].scale=(relPelvisWidth,relPelvisHeight,relPelvisWidth)
    
    relAbdomenWidth=getScaleX(bones['abdomenLower'])
    relAbdomeneight=relHeight
    bones['abdomenLower'].scale=(relAbdomenWidth,relAbdomeneight,relAbdomenWidth)
    
    # Arms
    armThickness=getScaleX(bones['lShldrBend'])
    relArmLength= relHeight * convertZerobased(settings.ARM_relArmLength)
    bones['lShldrBend'].scale=(armThickness,relArmLength,armThickness)
    bones['rShldrBend'].scale=(armThickness,relArmLength,armThickness)
    
    armThickness=getScaleX(bones['lForearmTwist'])
    bones['lForearmTwist'].scale=(armThickness,relArmLength,armThickness)
    bones['rForearmTwist'].scale=(armThickness,relArmLength,armThickness)
    
    # legs
    relLegWidth=getScaleX(bones['lThighBend'])
    relLegHeight=relHeight * settings.ARM_relLegHeight
    bones['lThighBend'].scale=(relLegWidth,relLegHeight,relLegWidth)
    bones['rThighBend'].scale=(relLegWidth,relLegHeight,relLegWidth)
    
    # chest
    relChestHeight=settings.ARM_relChestHeight
    bones['chestLower'].scale=(1,relChestHeight,1)  
    


    armBendLength=(1+settings.ARM_relArmLength)/2 # Needs to be a bit shorter
    bones['lForearmBend'].scale=(1,1,1)
    bones['rForearmBend'].scale=(1,1,1)

    print('END: Set body length and proportions and scale')

    

def convertZerobased(val):
    return 1+(val/10)

def centimeters(val):
    return val/100

def resetScale():
    active = bpy.context.active_object #NEEDS TO BE ARMATURE
    
    bones=active.pose.bones
    

    # Prepare all bones
    for bone in bones:
        bone.driver_remove('scale')
        #reset to normal
        bone.scale=(1,1,1)

def getRelHeight(val):
    return val/1.7

def getScaleY(bone):
    return bone.scale[1]
def getScaleX(bone):
    return bone.scale[0]

