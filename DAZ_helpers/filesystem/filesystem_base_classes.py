from typing import Callable  # noqa: I001, UP035
import bpy
import os

from ...system.utils.blender_environment_functions import (
    show_default_cursor,
    show_spinning_cursor,
)
from ..utils.checks_functions import IMG_EXT, is_image
from typing import Protocol

from .file_browser_functions import get_filtered_files


NOT_NEEDED = {"ctrl", "dhdm"}


class FileTreeNode:
    isopen = False
    level = 0
    name = ""
    path = ""
    is_folder = False
    images = []
    size = 0
    children = []
    parent = None
    selected: bool

    def __init__(self, level, name, path, children, size, is_folder):

        self.level = level
        self.children = children
        self.isopen = False
        self.name = name
        self.path = path
        self.size = size
        self.is_folder = is_folder

    def set_parents(self):
        if not self.children:
            return

        for child in self.children:
            if child:
                child.parent = self

        return self

    def select(self):
        self.selected = True

    def deselect(self):
        self.selected = False

    def get_selected(self):

        selected = []
        if self.selected:
            selected += self

        if self.children:
            for child in self.children:
                selected += child.get_selected()

        return selected

    def hasParents(self):
        return self.parent

    def show_me(self):

        if not self.parent:
            return True

        if not self.parent.isopen:
            return False

        parent: FileTreeNode = self.parent
        return parent.show_me()


class FileTreeNodeForUI(bpy.types.PropertyGroup):
    level = 0
    name = ""
    path = ""
    is_folder = False
    images = []
    size = 0
    children = []
    parent = None
    treenode = None

    def set(self, treenode: FileTreeNode):

        self.treenode = treenode
        self.level = treenode.level
        self.name = treenode.path
        self.path = treenode.path
        self.size = treenode.size
        self.is_folder = treenode.is_folder


class UIList_BaseContent(bpy.types.PropertyGroup):
    user_string: bpy.props.StringProperty()  # type: ignore
    display_flatlist: bpy.props.CollectionProperty(type=FileTreeNodeForUI)  # type: ignore
    display_imagelist: bpy.props.CollectionProperty(type=FileTreeNodeForUI)  # type: ignore
    selected_item_index: bpy.props.IntProperty()  # type: ignore
    selected_image_index: bpy.props.IntProperty()  # type: ignore


class base_filefolder_list_button:
    file_type: bpy.props.StringProperty()  # type: ignore
    browser_id: bpy.props.StringProperty()  # type: ignore
    tree_node_path: bpy.props.StringProperty()  # type: ignore
    action_type: bpy.props.StringProperty()  # type: ignore
    index: bpy.props.IntProperty()  # type: ignore

    def set_my_index_as_selected_index(self):
        file_browser = self.get_file_browser()
        file_browser.set_selected_index(self.index)

    def get_file_browser(self):
        return BaseFileBrowser.get_browser(self.browser_id)


class I_FileBrowser(Protocol):
    root_path: str
    folder_tree: dict

    def update_all(self, do_cache=True): ...

    """Updates 
    1: all flatlists, including those for presentation in the UL list.
    2: The cache, with the filies and folders found on the file system.
    """

    def get_folder_flatlist() -> list[FileTreeNode]: ...

    def get_id() -> str: ...


class base_UL_file_folder_browser_list:
    use_filter_show = True
    file_browser: I_FileBrowser  # Given by the sub-class
    file_type: str

    def draw_item(
        self,
        context,
        layout,
        data,
        item,
        icon,
        sourceObject,
        active_propname,
        index=0,
        flt_flag=0,
    ):

        file_browser = self.file_browser
        flatlist = file_browser.get_folder_flatlist()

        tree_node = get_node_by_path(flatlist, item.name)

        if not tree_node:
            print("NOT FOUND:", item.name)
            return

        if not tree_node.show_me():
            # PArent is closed
            return

        open_close_icon = "TRIA_RIGHT"
        if tree_node.isopen:
            open_close_icon = "TRIA_DOWN"

        # Draw the row
        frame = layout.row(align=True)
        draw_separator(frame, tree_node.level)

        if tree_node.is_folder:
            op: base_filefolder_list_button = frame.operator(
                operator="object.folder_toggle_openclose_daz",
                text="",
                icon=open_close_icon,
                emboss=False,
            )
            op.tree_node_path = tree_node.path
            op.browser_id = self.browser_id  # Set when subclassing this class
            op.index = index  # Flatlist index, from UIList_BaseContent object

            op: base_filefolder_list_button = frame.operator(
                operator="object.folder_toggle_openclose_daz",
                text="",
                icon="FILE_FOLDER",
                emboss=False,
            )
            op.tree_node_path = tree_node.path
            op.browser_id = self.browser_id  # Set when subclassing this class
            op.index = index  # Flatlist index, from UIList_BaseContent object
            frame.label(text=tree_node.name)

        elif is_image(tree_node.path):
            draw_separator(frame, 6)
            frame.label(text=tree_node.name, icon="FILE_IMAGE")
        else:
            draw_separator(frame, 3)

            op: base_filefolder_list_button = frame.operator(
                operator="object.folder_open_daz_file",
                text="",
                icon="BACK",
                emboss=False,
            )
            op.tree_node_path = tree_node.path
            op.browser_id = self.browser_id  # Set when subclassing this class
            op.file_type = self.file_type  # Set when subclassing this class

            icon = "PROP_OFF"

            filename = os.path.basename(tree_node.path)

            if is_jcm(filename):
                icon = "CONSTRAINT_BONE"

            if is_body(filename):
                icon = "OUTLINER_OB_ARMATURE"

            if is_head(filename):
                icon = "USER"

            if is_nails(filename):
                icon = "MESH_CAPSULE"

            if is_navel(filename):
                icon = "PROP_OFF"

            op: base_filefolder_list_button = frame.operator(
                operator="object.folder_open_daz_file",
                text="",
                icon=icon,
                emboss=False,
            )
            op.tree_node_path = tree_node.path
            op.browser_id = self.browser_id  # Set when subclassing this class
            op.file_type = self.file_type  # Set when subclassing this class

            frame.label(text=tree_node.name)

    def filter_items(self, context, obj, propname):

        file_browser = self.file_browser

        node_flatlist = file_browser.get_folder_flatlist()
        render_list = [i.name for i in file_browser.UIlist_content.display_flatlist]

        # The list is based on data[propertyname]
        # The filter then builds an indexed list per item to state "show"/"hide"

        flt_flags = []
        flt_neworder = []

        helper_funcs = bpy.types.UI_UL_list
        filtering_by_name = False

        def filter_set(i, isVisible):
            # self.bitflag_filter_item allows a shape key to be shown.
            # 0 will prevent a shape key from being shown.

            flt_flags[i] = self.bitflag_filter_item if isVisible else 0

        def filter_get(i):

            return flt_flags[i] != 0

        renewSearch = False
        name_filters = [False] * len(node_flatlist)

        if self.filter_name:
            filtering_by_name = True

            for i in range(len(flt_flags)):
                if flt_flags[i] == self.bitflag_filter_item:
                    name_filters[i] = True
        else:
            # Initialize every shape key as visible.
            flt_flags = [self.bitflag_filter_item] * len(render_list)

        for idx, item_name in enumerate(render_list):
            node = get_node_by_path(node_flatlist, item_name)

            if not node:
                continue

            nodeHasParents = node.hasParents()

            if nodeHasParents and not node.show_me():
                filter_set(idx, isVisible=False)  # Hide item

        return flt_flags, flt_neworder

    def find_file_node(self, path):

        filebrowser = self.file_browser
        flatlist = filebrowser.get_folder_flatlist()

        for item in flatlist:
            if item.path == path:
                return item

        return None


class base_UL_image_browser_list:
    use_filter_show = True
    file_browser: I_FileBrowser  # Given by the sub-class
    file_type: str

    def draw_item(
        self,
        context,
        layout,
        data,
        item: FileTreeNodeForUI,
        icon,
        sourceObject,
        active_propname,
        index=0,
        flt_flag=0,
    ):
        filepath = item.path
        filename = item.name

        img = bpy.data.images.get(filename)
        if img is None or img.filepath != filepath:
            try:
                img = bpy.data.images.load(filepath, check_existing=True)
            except RuntimeError:
                print(f"ERROR: image: '{filepath}' not found")

        if img.preview is None:
            img.preview_ensure()
        if img.preview is not None:
            bpy.app.timers.register(
                lambda img=img, icon_size=150: set_preview_size(img, icon_size),
                first_interval=0.5,
            )

        col = layout.box()
        icon_id = img.preview.icon_id if img.preview else 0

        # Assuming icon_id is already obtained
        # The base size of template_icon is approximately 32px per unit
        # To display an image around 64px, scale can be set to approximately 2.0
        col.template_icon(icon_value=icon_id, scale=8.0)

        clean_name = filename.split(".")[0]

        # Optional: bigger hit area
        op = col.operator("image.select_from_folder", text=clean_name)
        # Pass the filepath as a property to the operator
        op.filepath = filepath

    def filter_items(self, context, obj, propname):

        file_browser = self.file_browser

        node_flatlist = file_browser.get_folder_flatlist()
        render_list = [i.name for i in file_browser.UIlist_content.display_flatlist]

        # The list is based on data[propertyname]
        # The filter then builds an indexed list per item to state "show"/"hide"

        flt_flags = []
        flt_neworder = []

        helper_funcs = bpy.types.UI_UL_list
        filtering_by_name = False

        def filter_set(i, isVisible):
            # self.bitflag_filter_item allows a shape key to be shown.
            # 0 will prevent a shape key from being shown.

            flt_flags[i] = self.bitflag_filter_item if isVisible else 0

        def filter_get(i):

            return flt_flags[i] != 0

        renewSearch = False
        name_filters = [False] * len(node_flatlist)

        if self.filter_name:
            filtering_by_name = True

            for i in range(len(flt_flags)):
                if flt_flags[i] == self.bitflag_filter_item:
                    name_filters[i] = True
        else:
            # Initialize every shape key as visible.
            flt_flags = [self.bitflag_filter_item] * len(render_list)

        for idx, item_name in enumerate(render_list):
            node = get_node_by_path(node_flatlist, item_name)

            if not node:
                continue

            nodeHasParents = node.hasParents()

            if nodeHasParents and not node.show_me():
                filter_set(idx, isVisible=False)  # Hide item

        return flt_flags, flt_neworder

    def find_file_node(self, path):

        filebrowser = self.file_browser
        flatlist = filebrowser.get_folder_flatlist()

        for item in flatlist:
            if item.path == path:
                return item

        return None


class BaseListManager:
    _isntances = {}

    UIlist_content: UIList_BaseContent | str
    display_contentList: list[str]

    # Injected
    _index_change_method: Callable[[any], int]
    text_change_method: Callable[[any, any, str], int]
    """setup: text_change_method(context, self, text)"""

    selected_item: any

    def set_UIlistcontent_reference(self, lc: UIList_BaseContent | str):
        self.UIlist_content = lc

    def get_selected_item(self):
        if isinstance(self.UIlist_content, str):
            return None

        sel_index = self.UIlist_content.selected_item_index
        flaslist = self.UIlist_content.display_flatlist
        if sel_index >= 0 and sel_index < len(flaslist):
            return flaslist[sel_index]

        return None

    def is_initialized(self, context):
        return self.get_list_content(context)

    def get_list_content(self, context):
        if not hasattr(self, "UIlist_content"):
            return

        if isinstance(self.UIlist_content, str):
            varname = self.UIlist_content

            UIlist_content = getattr(context.scene, varname)
            self.set_UIlistcontent_reference(UIlist_content)

        return self.UIlist_content

    def on_item_select(self, context, selected_item_index):

        self.selected_item = self.UIlist_content.display_flatlist[selected_item_index]

        # If we have a method injected from another source: execute as well
        if hasattr(self, "_index_change_method") and self._index_change_method:
            self._index_change_method(context, self, self.selected_item)

    def on_text_change(self, context, text):

        # If we have a method injected from another source: execute as well
        if hasattr(self, "_text_change_method") and self._index_change_method:
            self.text_change_method(context, self, text)


class FileBrowserCache:
    cache = None

    def __init__(self):
        self.cache = {}

    def save(self, browser: I_FileBrowser):
        root_path = browser.root_path
        self.cache[root_path] = browser.folder_tree

    def retrieve(self, browser: I_FileBrowser):
        # As we switch to different content folders,
        # it is handy to cache the ones we visis
        root_path = browser.root_path
        if len(root_path) < 10:
            return False

        if root_path in self.cache:
            # Inject cached folder structure into browser
            browser.folder_tree = self.cache[root_path]

            # Update all the browser (flat)lists.
            # Since we just retrieved tree from cache,
            # we do not need to cache it.
            browser.update_all(do_cache=False)

            return True  # Cached folders

        return False  # No cached folders


class BaseFileBrowser(BaseListManager):
    folder_flatlist: list[FileTreeNode]

    # Class level var
    folders_structure_cache = FileBrowserCache()
    browsers: dict = {}
    root_dir: str

    @classmethod
    def register(cls, browsers: list[I_FileBrowser]):
        for browser in browsers:
            cls.browsers[browser.get_id()] = browser

    @classmethod
    def get_browser(cls, browser_id) -> I_FileBrowser | None:
        if not browser_id in cls.browsers:
            return None

        return cls.browsers[browser_id]

    def initialize_root_dir(self, root_dir):

        if not hasattr(self, "root_dir"):
            self.root_dir = ""
            return

        if root_dir == self.root_dir:
            # Already done
            return

        if root_dir:
            # eDefer to timer so we can set vale
            bpy.app.timers.register(
                lambda: self.refresh_folders(root_dir, search_depth=0),
                first_interval=0.5,
            )

    def get_selected_path(self):
        if hasattr(self, "selected_item") and hasattr(self.selected_item, "name"):
            return self.selected_item.name

        return None

    def build_ui_contentlist(self, filenames: list[str]):
        display_imagelist = self.UIlist_content.display_imagelist
        display_imagelist.clear()

        self.display_contentList = filenames

        directory = self.get_selected_path()

        for filename in filenames:
            filepath = os.path.join(directory, filename)
            new: FileTreeNodeForUI = display_imagelist.add()
            new.path = filepath
            new.name = filename

    def get_id(self):
        return f"id_{id(self)}"

    def get_filebrowser_id(self):
        return f"UL_FiLEBROWSER_{self.get_id()}"

    def get_imagebrowser_id(self):
        return f"UL_IMAGEBROWSER_{self.get_id()}"

    def draw_filebrowser(self, context, layout):
        draw_file_browser(
            layout,
            self,
            self.get_filebrowser_id(),
        )

    def draw_imagebrowser(self, context, layout):
        draw_DAZ_folder_item_images_ul_list(
            context, layout, self.get_imagebrowser_id(), self
        )

    def save_to_cache(self):
        BaseFileBrowser.folders_structure_cache.save(self)

    def retrieve_folder_structure_from_cache(self):
        return BaseFileBrowser.folders_structure_cache.retrieve(self)

    _draw_browser_method = None

    def __init__(self):
        self._draw_browser_method = None
        self.folder_flatlist = []
        self.folder_tree = None

        self.register([self.get_id()])

    def set_drawmethod(self, draw_browser_method):
        self._draw_browser_method = draw_browser_method

    def present_filebrowser(self, context, layout):
        if self._draw_browser_method:
            self._draw_browser_method(context, layout, self)

    def refresh_folders(
        self,
        root_path,
        node: FileTreeNode = None,
        ui_list: UIList_BaseContent = None,
        search_depth=100,
        include_files=True,
        use_cache=True,
    ):

        if self.source_type == "daz":
            search_depth = 0
            include_files = False

        if ui_list:
            self.UIlist_content = ui_list

        if node:
            # Use node
            if not use_cache and node.children:
                print(f"Refresh folder-content '{node.name}'")
            if not node.children or not use_cache:
                print("Load NODE F stru:", node.path)
                node.children = get_folder_structure(
                    node.path,
                    node.level + 1,
                    search_depth=search_depth,
                    include_files=include_files,
                    use_cache=use_cache,
                )
                node.set_parents()

                print("Added", len(node.children), "children")

        else:
            # Ensure trailing separator so Blender opens INSIDE the folder rather than selecting it
            if not root_path:
                print(
                    f"utils_filesystem - FileBrowserValues - refresh_folders: No root path found for source type {self.source_type}"
                )
                return

            if use_cache and self.retrieve_folder_structure_from_cache():
                print(f"Root retrieved from cache: '{self.rooot_path}'")
                return

            # Recursively load folder structure
            print(
                f"utils_filesystem - FileBrowserValues - refresh_folders: Load folder structure: '{root_path}', depth: {search_depth}"
            )
            self.folder_tree = []
            tree = get_folder_structure(
                root_path, search_depth=search_depth, include_files=include_files
            )

            if not tree:
                print(
                    f"utils_filesystem - FileBrowserValues - refresh_folders: \nNo folders found in '{root_path}'"
                )
                return

            self.folder_tree = tree
            self.folder_flatlist.clear()
            make_flatlist(self.folder_tree, self.folder_flatlist)
            print(
                "utils_filesystem - FileBrowserValues - refresh_folders:",
                len(self.folder_tree),
                "flatlist=",
                len(self.folder_flatlist),
            )

        # Update all, make flatlists, set global vars
        self.update_all()
        print("FLATLIST LEN=", len(self.folder_flatlist))

    def update_all(self, do_cache=True):

        print("UPDATE ALL LISTS")
        self.folder_flatlist = make_flatlist(self.folder_tree, [])

        flatlist = self.UIlist_content.display_flatlist
        # Clear and fill scene flatlist
        flatlist.clear()

        for item in self.folder_flatlist:
            new: FileTreeNodeForUI = flatlist.add()
            new.name = item.path
            new.is_folder = item.is_folder

        if do_cache:
            self.save_to_cache()


################################################################
# P{RESENTATION FUNCTIONS


def draw_DAZ_folder_item_images_ul_list(
    context,
    layout,
    list_id: str,
    filebrowser: BaseFileBrowser = None,
):
    if not filebrowser.get_list_content(context):
        return

    directory = filebrowser.get_selected_path()

    # Validate folder
    if not directory or not os.path.isdir(directory):
        layout.label(text="Invalid folder path", icon="ERROR")
        return

    if directory != filebrowser.previous_folder_scan:
        filebrowser.previous_folder_scan = directory
        valid_ext = IMG_EXT
        # Load file names from selected directory
        filelist = get_filtered_files(directory, valid_ext)
        filebrowser.build_ui_contentlist(filelist)

    display_files = filebrowser.display_contentList

    if not display_files:
        layout.label(text="No images found", icon="INFO")
        return

    header = layout.row()
    header.label(text=f"{len(display_files)} image(s)", icon="IMAGE_DATA")

    layout.template_list(
        list_id,
        f"{list_id}_id",
        filebrowser.UIlist_content,
        "display_imagelist",
        filebrowser.UIlist_content,
        "selected_image_index",
        rows=10,
    )


def draw_DAZ_folder_item_images_old(
    context,
    layout,
    columns=2,
    icon_size=128,
    max_rows=0,
    daz_filebrowser: BaseFileBrowser = None,
):
    if not daz_filebrowser.get_list_content(context):
        return

    directory = daz_filebrowser.get_selected_path()

    # Validate folder
    if not directory or not os.path.isdir(directory):
        layout.label(text="Invalid folder path", icon="ERROR")
        return

    if directory != daz_filebrowser.previous_folder_scan:
        daz_filebrowser.previous_folder_scan = directory
        valid_ext = IMG_EXT
        # Load file names from selected directory
        daz_filebrowser.display_contentList = get_filtered_files(directory, valid_ext)

    display_files = daz_filebrowser.display_contentList

    if not display_files:
        layout.label(text="No images found", icon="INFO")
        return

    # Outer box acts as the scroll container visual boundary.
    # Blender adds a scrollbar to the *region* when content overflows,
    # so we just need to make sure the content is tall enough to overflow.
    scroll_box = layout.box()

    # Header (optional, keeps context visible while scrolling)
    header = scroll_box.row()
    header.label(text=f"{len(display_files)} image(s)", icon="IMAGE_DATA")

    # The grid itself
    grid = scroll_box.grid_flow(
        columns=columns,
        even_columns=True,
        even_rows=True,
        align=True,
    )

    rows_drawn = 0
    for idx, filename in enumerate(display_files):
        # Optional row limit (scroll reveals the rest because region overflows)
        if max_rows > 0 and (idx // columns) >= max_rows:
            break

        filepath = os.path.join(directory, filename)

        img = bpy.data.images.get(filename)
        if img is None or img.filepath != filepath:
            try:
                img = bpy.data.images.load(filepath, check_existing=True)
            except RuntimeError:
                continue

        if img.preview is None:
            img.preview_ensure()
        if img.preview is not None:
            bpy.app.timers.register(
                lambda img=img, icon_size=icon_size: set_preview_size(img, icon_size),
                first_interval=0.5,
            )

        col = grid.box()
        icon_id = img.preview.icon_id if img.preview else 0

        # Assuming icon_id is already obtained
        # The base size of template_icon is approximately 32px per unit
        # To display an image around 64px, scale can be set to approximately 2.0
        col.template_icon(icon_value=icon_id, scale=8.0)

        clean_name = filename.split(".")[0]

        # Optional: bigger hit area
        op = col.operator("image.select_from_folder", text=clean_name)
        # Pass the filepath as a property to the operator
        op.filepath = filepath

        if (idx + 1) % columns == 0:
            rows_drawn += 1

    # If we limited rows and there are more, hint that scrolling reveals them
    if max_rows > 0 and len(display_files) > max_rows * columns:
        scroll_box.label(
            text=f"... and {len(display_files) - max_rows * columns} more (scroll)",
            icon="THREE_DOTS",
        )


def draw_file_browser(layout, filebrowser: BaseFileBrowser, uilist_id: str):
    layout.template_list(
        uilist_id,
        f"{uilist_id}_id",
        filebrowser.UIlist_content,
        "display_flatlist",
        filebrowser.UIlist_content,
        "selected_item_index",
        rows=10,
    )


###############################################################
# Utility-functions used by the file browser
def make_flatlist(dir_tree_list, flatlist):

    for node in dir_tree_list:
        flatlist.append(node)
        if node.children:
            make_flatlist(node.children, flatlist)

    return flatlist


def get_folder_structure(
    start_path, level=0, depth=0, search_depth=0, include_files=False
):

    if len(start_path) < 10:
        return []

    if depth > search_depth:
        return

    if not os.path.exists(start_path):
        print(
            f"utils_filesystem - get_folder_structure: folder not found: '{start_path}'"
        )
        return []

    # Start with empty array
    result: list[FileTreeNode] = []
    _files: list[str] = []
    folders: list[str] = []

    show_spinning_cursor()

    try:
        content = os.scandir(start_path)
        if include_files:
            print("Filea and folders")
            # Dirs
            folders = sorted(
                [entry.name for entry in content if entry.is_dir()], key=str.lower
            )
            # Files
            content = os.scandir(start_path)
            _files = sorted(
                [
                    entry.name
                    for entry in content
                    if (entry.is_file() and is_wanted_file(entry.name))
                ],
                key=str.lower,
            )
            print(
                f"FILES search_depth={search_depth}, '{start_path}' :\n",
                folders,
                _files,
            )
        else:
            print("Dirs only")
            # Dirs only
            folders = sorted(
                [entry.name for entry in content if entry.is_dir()], key=str.lower
            )

    except PermissionError:
        show_default_cursor()
        return result

    show_default_cursor()

    for entry in folders:
        full_path = os.path.join(start_path, entry, "")
        result.append(
            FileTreeNode(
                name=entry,
                path=full_path,
                is_folder=True,
                level=level,
                size=0,
                children=get_folder_structure(
                    start_path=full_path,
                    level=level + 1,
                    depth=depth + 1,
                    search_depth=search_depth,
                    include_files=include_files,
                ),
            )
        )
    for entry in _files:
        full_path = os.path.join(start_path, entry)
        result.append(
            FileTreeNode(
                name=entry,
                path=full_path,
                is_folder=False,
                level=level,
                size=0,
                children=[],
            )
        )

    for item in result:
        item.set_parents()

    return result


def is_wanted_file(file_name):
    file_name = file_name.lower()
    for item in NOT_NEEDED:
        if item in file_name:
            return False

    return True


def get_node_by_path(flatlist, path):
    for node in flatlist:
        if node.path == path:
            return node


def is_jcm(path):
    return "jcm" in path.lower()


def is_body(path):
    return "body" in path.lower() or "fbm" in path.lower()


def is_head(path):
    return "head" in path.lower() or "fhm" in path.lower()


def is_nails(path):
    return "nail" in path.lower()


def is_navel(path):
    return "navel" in path.lower()


def display_image(full_path, layout, scale=8):
    filepath = full_path

    filename = os.path.basename(full_path)

    img = bpy.data.images.get(filename)
    if img is None or img.filepath != filepath:
        try:
            img = bpy.data.images.load(filepath, check_existing=True)
        except RuntimeError:
            print(f"Unable to load image '{filepath}'")

    if img.preview is None:
        img.preview_ensure()
    if img.preview is not None:
        bpy.app.timers.register(
            lambda img=img, icon_size=70: set_preview_size(img, icon_size),
            first_interval=0.5,
        )

    if scale > 1:
        layout = layout.box()

    icon_id = img.preview.icon_id if img.preview else 0

    # Assuming icon_id is already obtained
    # The base size of template_icon is approximately 32px per unit
    # To display an image around 64px, scale can be set to approximately 2.0
    layout.template_icon(icon_value=icon_id, scale=scale)


def draw_separator(layout, count):
    for _ in range(count):
        layout.separator(factor=1)


def set_preview_size(img, icon_size):
    return
    img.preview.icon_size = icon_size
