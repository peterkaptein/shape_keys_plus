from ...memory import *
from .shapekey_properties_drivers_functions import *
from .utils_shapekey_copy import *

#################################################################
# HELPER FUNCTIONS
    
def ensure_folder(tree:PkTree,parent_node_name,folder_name=None):
    
    parentNode=tree.getNodeByName(parent_node_name)
    if not parentNode:
       parentNode = tree.add_new_folder_to_tree(None,folder_name) 


    childNode=tree.getNodeByName(folder_name)
    if not childNode:
        childNode=tree.add_new_folder_to_tree(parent_node_name,folder_name) 
        
    return parentNode.addChild(childNode)

def handle_parent_child_relationship(source_node, dest_tree,copied_shape_key, copy_name):
    # Get parent
    parent_node_name=(source_node and source_node.parent and source_node.parent.name) or None
    parent_node_in_target=dest_tree.getNodeByName(parent_node_name) or dest_tree.rootNode

    tree_node=None

    if not dest_tree.hasNode(copy_name):
        # New shape key, add as child
        print("New shapekey",copy_name)
        tree_node=parent_node_in_target.addShapeKeyAsChild(copied_shape_key)    

    else:
        # Existing shape key, get node, update shapekey
        tree_node=dest_tree.getNodeByName(copy_name)
        tree_node.setShapeKey(copied_shape_key)

    # ensure it is in proper folder
    print(f"parent '{tree_node.name}' to: '{parent_node_in_target.name}'")
    parent_node_in_target.addChild(tree_node)
    dest_tree.updateAndSanitizeFlatTree()

    print("New ancestors:",tree_node.getAncestryNames([],debug=True))

    if dest_tree.rootNode.hasParents():
        print("Rootnode has parent")
        dest_tree.rootNode.parent=None

def replicate_folder_structure(source_object, source_node:TreeNode,dest_tree:PkTree):
    parent_node_name=dest_tree.rootNode.name
            
    # Ensure folder structure
    #source_tree.fixFolderParents()
    ancesters=source_node.getAncestryNames([],debug=True)

    print(f"Copy folder structure from '{source_object.name}' with parent: '{source_node.parent.name}':",ancesters)

    # Start from oldest first
    for folder_name in ancesters:
        ensure_folder(dest_tree, parent_node_name, folder_name)
        parent_node_name=folder_name
