import math

DAZ_CLONE_MAP={
    "G9":"CloneGenesis9",
    "G2M":"CloneGenesis2Male",
    "G3M":"CloneGenesis3Male",
    "G8M":"CloneGenesis8Male",
    "G2F":"CloneGenesis2Female",
    "G3F":"CloneGenesis3Female",
    "G8F":None,

}

BAKED_POSE="Baked_Pose"

g9_stance_rotations = {
    # --- LEFT ARM (Brings the T-Pose arm down and slightly forward) ---
    "l_shoulder":    (math.radians(0.0),   math.radians(0.0),   math.radians(-3.0)),
    "l_upperarm":   (math.radians(-4),  math.radians(0), math.radians(0)),
    "l_forearm":   (math.radians(3),   math.radians(0.0),   math.radians(0)),
    
    # --- RIGHT ARM (Brings the T-Pose arm down and slightly forward) ---
    "r_shoulder":    (math.radians(0.0),   math.radians(0.0),   math.radians(3.0)),
    "r_upperarm":   (math.radians(-4),   math.radians(0),  math.radians(0)),
    "r_forearm":   (math.radians(3),   math.radians(0.0),   math.radians(0)),
    
    # --- LEFT LEG (Spreads the thighs outward to line up with the A-Pose angle) ---
    "l_thigh":       (math.radians(-.65),   math.radians(0),   math.radians(-5.8)),
    "l_foot":        (math.radians(0.0),   math.radians(0),  math.radians(0.0)), # Counter-rotates foot to stay flat
    
    # --- RIGHT LEG (Spreads the thighs outward to line up with the A-Pose angle) ---
    "r_thigh":       (math.radians(-0.65),   math.radians(0),  math.radians(5.8)),
    "r_foot":        (math.radians(0.0),   math.radians(0),   math.radians(0.0)),  # Counter-rotates foot to stay flat
    
    "l_hand": (math.radians(-4.0),   math.radians(0),   math.radians(0.0)),
    "r_hand": (math.radians(-4.0),   math.radians(0),   math.radians(0.0))
}

g3_stance_rotations = {
    # --- LEFT ARM (Brings the T-Pose arm down and slightly forward) ---
    
    "lShldrBend":   (math.radians(0),  math.radians(0), math.radians(-45)),
    "rShldrBend":   (math.radians(0),   math.radians(0),  math.radians(45)),
}

CLOTHING_ARMATURE_STANCE={
    "G9":None, #g9_stance_rotations,
    "G2M":g3_stance_rotations,
    "G3M":g3_stance_rotations,
    "G8M":None,
    "G8F":None,
    "G2F":g3_stance_rotations,
    "G3F":g3_stance_rotations,
}