# base class for data objects
import json
import os

from ...DAZ_helpers.utils.data_load_save_functions import ensure_directory
from ...DAZ_helpers.utils.data_parsing_functions import (
    inject_json_into_object,
    load_and_inject_jsondata_into_class,
)
from ...DAZ_helpers.utils.selected_object_functions import get_selected_mesh
from ...DAZ_helpers.utils.user_file_context_functions import (
    get_selected_object_context_dir,
)
from ..utils.blender_collection_functions import get_parent_collection_name
from ..utils.string_functions import make_filename_safe


class dataclass_json_import_export:
    export_subfolder:str=""

    def get_json(self):
        json_string = json.dumps(self, default=lambda o: o.__dict__, indent=2)
        return json_string  # json.dumps(self, indent=2)()

    def inject_from_json(self, json_string):
        inject_json_into_object(self, json_string)
        
    def save_structure(self):
        start_path=get_selected_object_context_dir()        
        export_sub_folder=self.export_subfolder

        if not export_sub_folder:
            print("No export_file_context set")
            return

        # Get selected mesh, 
        selected=get_selected_mesh()

        # extract JSON from objecct
        json_str=self.get_json()

        # We use the collection name as file name
        file_name=make_filename_safe(get_parent_collection_name(selected))
        output_path=os.path.join(start_path, export_sub_folder, f"{file_name}.ik_setup")
        ensure_directory(full_path=output_path)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(json_str)

    def load_structure(self,full_path):
        load_and_inject_jsondata_into_class(full_path, self)

