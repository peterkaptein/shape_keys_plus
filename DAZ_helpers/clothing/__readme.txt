The clothing-section does the following:

BASICS:
This code:
1: Imports DAZ clothing items
2: Attaches them to a character-mesh in the following ways:
   a: Bind to armature via vertext weight-copies from the character-mesh 
   b: Transfer Joint Correction Modifiers (JCMs) from the character to the clothing mesh
   c: Bind the clothing mesh to the character via Displacement modifier (if wanted)

Terminology:
Character mesh - The character you pose and dress
Shape keys - An "extra layer" on the mesh, allowing you to change the shape of that 
    mesh, as an optional addition that you can turn on and off, and mix with other 
    shape keys.
JCM - Joint Correction Modifier - Shape Keys to make the character look more natural, 
    by correcting the mesh when arms, legs, etc are twisted and bent.
Pose Baking - Turning a pose into a shape key, that you then can turn on, off and mix
    with other shapes. Mostly used here to fit cloting from other sources 
    to the character mesh

A: CONVERSION:
To convert clothing shapes to fit the character, we follow the following steps:

1: Pose matching - Clothing mesh
    The pose of the cloting mesh is made to overlap the pose of the character.

2: Shape matching - Character mesh
    In case of known shapes (DAZ genesis versions) the converter 
    will activate the matching "Genesis X" shape key on the character,
    which will match the pose of the clothing-mehs, and work from there.


B: SHAPE AND VERTEX WEIGHT PROJECTION:
Once the clothing-mesh and character-mesh overlap, the following is projected:

Clothing:
Step 1: Bake the Pose - We bake the pose to make the clothing "fit" the character 
        into a shape key.
Step 2: Wrapping / Apply the Surface Deform modifier (SDM) - We make the clothing 
        mesh follow any deformation of the character-mesh, including applied shape keys 
        on the character mesh.
Step 3: Transfer the Vertex Weights - To make the clothing mesh follow the armature
        we transfer missing vertex weights to the cloting mesh.
Step 4: Transfer the JCM Shape Keys - Using the SDM, we transfer JCM-shape-keys and their drivers to 
        the clothing mesh. 

Required:
1: SDM, "Quads to triangles" modifier on the character mesh. Quads can "fold into themselves"
    leading to errors, and blocking the SDM. Triangles do not have this problem.

C: PARENTING

Clothing:
Step 1: Parent the clothing to the character armature - The clothing mesh
        is parented to the character armature. The transferred weight paints and shape keys
        help the clothing mesh to move appropiately with the character mesh.
Step 2: Move the cloting meshes ingo a "character/clothing" collection. This helps
        to organize the assets in the Blender-file.

