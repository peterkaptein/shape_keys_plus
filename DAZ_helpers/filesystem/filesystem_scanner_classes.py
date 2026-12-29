import os
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Optional

import bpy  # type: ignore

from ..utils.user_file_context_functions import *
from .filesystem_base_classes import BaseListManager, FileTreeNode, FileTreeNodeForUI  # type: ignore


class FilesFolders:
    files: list[str] = []
    folders: list[str] = []

    def __init__(self, files, folders):
        self.files = files
        self.folders = folders


# ------------------------------------------------------------------
# Per-root state
# ------------------------------------------------------------------
class DirectoryScanner:
    root: str  # Root dir of state
    thread: Optional[threading.Thread] = None  # noqa: UP045
    scanned_dir_files_folders: deque = field(default_factory=deque)
    lock: threading.Lock = field(default_factory=threading.Lock)
    cancel_flag: list = field(default_factory=lambda: [True])  # [True] = keep going
    running: bool = False
    done: bool = False
    error: Optional[str] = None  # noqa: UP045
    count: int = 0

    # Tree results: {subdir_path: [file_names...]}
    tree: dict[str, FilesFolders] = field(default_factory=dict)
    folder_tree: list[FileTreeNode] = []
    folder_flatlist: list[FileTreeNode] = []
    dislay_flatlist: list[FileTreeNodeForUI] = []  # filtered by search

    # Flat index (populated on main thread as results drain)
    # Lists are cheap to append to and easy to search/iterate.
    all_dirs: list = field(default_factory=list)  # every directory path
    all_files: list = field(default_factory=list)  # every file path (full path)
    dir_set: set = field(default_factory=set)  # O(1) "is this a dir?" checks
    file_set: set = field(default_factory=set)  # O(1) "is this a file?" checks
    # Optional name index: basename -> [full paths] for fast lookups by name
    files_by_name: dict = field(default_factory=dict)
    dirs_by_name: dict = field(default_factory=dict)

    def __init__(self, root, running=True):
        self.root = root
        self.running = running
        self.scanned_dir_files_folders = deque()
        self.lock = threading.Lock()
        self.cancel_flag = [True]
        self.tree = {}
        self.folder_tree = []
        self.folder_flatlist = []
        self.dislay_flatlist = []
        self.all_dirs = []
        self.all_files = []
        self.dir_set = set()
        self.file_set = set()
        self.files_by_name = {}
        self.dirs_by_name = {}

    def build_folder_structure(
        self, start_path=None, level=0, depth=0, include_files=False
    ):
        """
        Recursively read the folder structure.
        Returns a nested list of dicts:
            {"name": ..., "path": ..., "type": "dir"|"file", "children": [...] (only for dirs)}
        """

        # Start with empty array
        folder_content: list[FileTreeNode] = []
        _files: list[str] = []

        if not start_path:
            start_path = self.root
            folder_content = self.folder_tree
            folder_content.clear()

        files_folders = self.read_dir(start_path)

        # Add folders to parsed tree
        for entry in files_folders.folders:
            full_path = os.path.join(start_path, entry)
            folder_content.append(
                FileTreeNode(
                    name=entry,
                    path=full_path,
                    is_folder=True,
                    level=level,
                    size=0,
                    children=self.build_folder_structure(
                        start_path=full_path,
                        level=level + 1,
                        depth=depth + 1,
                        include_files=include_files,
                    ),
                )
            )

        # Add files to parsed tree
        if include_files:
            for entry in files_folders.files:
                full_path = os.path.join(start_path, entry)
                folder_content.append(
                    FileTreeNode(
                        name=entry,
                        path=full_path,
                        is_folder=False,
                        level=level,
                        size=0,
                        children=[],
                    )
                )

        for item in folder_content:
            item.set_parents()

        return folder_content

    def make_flatlist(self, dir_tree_list=None):

        if not dir_tree_list:
            self.folder_flatlist.clear()
            dir_tree_list = self.folder_tree

        for node in dir_tree_list:
            self.folder_flatlist.append(node)
            if node.children:
                self.make_flatlist(node.children)

        for item in self.folder_flatlist:
            new: FileTreeNodeForUI = self.dislay_flatlist.add()
            new.name = item.path
            new.is_folder = item.is_folder

    def update_display_flatlist(self, list_manager: BaseListManager):
        if hasattr(list_manager, "UIlist_content") and list_manager.UIlist_content:
            self.dislay_flatlist = list_manager.UIlist_content.display_flatlist

    def find_files_by_name(self, filename, case_sensitive=True):
        """Return all full paths whose basename matches `filename`."""

        if case_sensitive:
            return list(self.files_by_name.get(filename, []))
        target = filename.lower()
        return [p for p in self.all_files if os.path.basename(p).lower() == target]

    def find_files_by_extension(self, ext):
        """ext like '.duf' or '.dsf'"""

        ext = ext.lower()
        return [p for p in self.all_files if p.lower().endswith(ext)]

    def find_dirs_by_name(self, dirname):

        return list(self.dirs_by_name.get(dirname, [])) if self else []

    def is_file(self, full_path):

        return bool(self and full_path in self.file_set)

    def is_dir(self, full_path):

        return bool(self and full_path in self.dir_set)

    def search_files(self, substring):
        """Slowest but most flexible: substring match anywhere in path."""

        return [p for p in self.all_files if substring in p]

    def walk(self, root_dir):
        """Iterate every (dir, files) pair, same shape as os.walk."""

        for d, files in self.tree.items():
            yield d, [], files

    def read_dir(self, dir_path) -> FilesFolders:
        """Return (files, folders) for a given directory path."""
        return self.tree.get(dir_path, FilesFolders([], []))


class FilesystemScanner:
    # Keyed by normalized root_dir
    directory_scanners: dict[str, DirectoryScanner] = {}

    _timer_active = False
    _registry_lock = threading.Lock()

    def timer_callback(self):

        with self._registry_lock:  # lock the thread while we read the states
            directory_scanners = list(self.directory_scanners.values())

        still_alive = False

        for scanner in directory_scanners:
            with scanner.lock:  # lock the thread while we drain the queue
                items = []
                while scanner.scanned_dir_files_folders:
                    items.append(scanner.scanned_dir_files_folders.popleft())

            for path, files, folders in items:
                if path == "__DONE__":
                    scanner.running = False
                    scanner.done = True
                elif path == "__ERROR__":
                    scanner.running = False
                    scanner.done = True
                    scanner.error = files
                    print(f"[DirMap] {scanner.root} -> ERROR: {files}")
                else:
                    # Update tree
                    scanner.tree[path] = FilesFolders(files, folders)
                    scanner.count += 1
                    print(path,folders)
                    # Update flat indexes
                    scanner.all_dirs.append(path)
                    scanner.dir_set.add(path)
                    base = os.path.basename(path) or path
                    scanner.dirs_by_name.setdefault(base, []).append(path)

                    for fname in files:
                        full = os.path.join(path, fname)
                        scanner.all_files.append(full)
                        scanner.file_set.add(full)
                        scanner.files_by_name.setdefault(fname, []).append(full)

            if scanner.running:
                still_alive = True

            # Build folder sturcture and flatlist for display
            scanner.build_folder_structure()
            scanner.make_flatlist()

        if still_alive:
            return 0.05  # keep timer alive

        self._timer_active = False
        return None  # stop timer

    def start_scan(self, root_dir: str) -> bool:

        if not root_dir or len(root_dir) < 10:
            return False
        
        root_dir = os.path.normpath(root_dir)

        scanner = self.directory_scanners.get(root_dir)
        if scanner and scanner.running:
            print(f"[DirMap] Already scanning {root_dir}")
            return False

        scanner = DirectoryScanner(root=root_dir, running=True)
        self.directory_scanners[root_dir] = scanner

        # This is doint the work
        scanner.thread = threading.Thread(
            target=self._scan_worker, # This is doint the work
            args=(scanner,),
            daemon=True,
            name=f"DirScan-{os.path.basename(root_dir) or root_dir}",
        )
        scanner.thread.start()

        if not self._timer_active:
            bpy.app.timers.register(self.timer_callback, first_interval=0.05)
            self._timer_active = True

        print(f"[DirMap] Started {root_dir}")
        return False

    def stop_scan(self, root_dir: str):
        scanner = self.directory_scanners.get(os.path.normpath(root_dir))
        if scanner and scanner.running:
            scanner.cancel_flag[0] = False

    def stop_all_scans(self):
        for scanner in self.directory_scanners.values():
            if scanner.running:
                scanner.cancel_flag[0] = False

    def is_scanning(self, root_dir: str) -> bool:
        state = self.directory_scanners.get(os.path.normpath(root_dir))
        return bool(state and state.running)

    def get_scanner(self, root_dir: str) -> Optional[DirectoryScanner]:  # noqa: UP045

        scanner = self.directory_scanners.get(os.path.normpath(root_dir))
        if not scanner:
            self.start_scan(root_dir)

        return self.directory_scanners.get(os.path.normpath(root_dir))

    def list_active_scans(self):
        return [r for r, s in self.directory_scanners.items() if s.running]

    def refresh_scan(self, root_dir: str):
        """Free memory for a finished scan."""
        root_dir = os.path.normpath(root_dir)
        scanner = self.directory_scanners.get(root_dir)
        if scanner:
            if scanner.running:
                self.stop_scan(root_dir)

            del self.directory_scanners[root_dir]

        self.read_dir(root_dir)
        return self.directory_scanners.get(root_dir)

    def read_dir(self, root_dir, dir_path):
        if not root_dir: return None

        root_dir = os.path.normpath(root_dir)
        scanner = self.directory_scanners.get(root_dir)

        if not scanner:
            self.start_scan(root_dir)

        return scanner.read_dir(dir_path)

    def find_files_by_name(self, root_dir, filename, case_sensitive=True):
        """Return all full paths whose basename matches `filename`."""
        scanner = self.get_scanner(root_dir)
        if not scanner:
            return []

        return scanner.find_files_by_name(filename, case_sensitive)

    def find_files_by_extension(self, root_dir, ext):
        """ext like '.duf' or '.dsf'"""
        scanner = self.get_scanner(root_dir)
        if not scanner:
            return []

        return scanner.find_files_by_extension(ext)

    def find_dirs_by_name(self, root_dir, dirname):
        scanner = self.get_scanner(root_dir)
        if not scanner:
            return []
        return scanner.find_dirs_by_name(dirname)

    def is_file(self, root_dir, full_path):
        scanner = self.get_scanner(root_dir)
        if not scanner:
            return False
        return scanner.is_file(full_path)

    def is_dir(self, root_dir, full_path):
        scanner = self.get_scanner(root_dir)
        if not scanner:
            return False
        return scanner.is_dir(full_path)

    def search_files(self, root_dir, substring):
        """Slowest but most flexible: substring match anywhere in path."""
        scanner = self.get_scanner(root_dir)
        if not scanner:
            return []
        return scanner.search_files(substring)

    def walk(self, root_dir):
        """Iterate every (dir, files) pair, same shape as os.walk."""
        scanner = self.get_scanner(root_dir)
        if scanner:
            for d, files in scanner.tree.items():
                yield d, [], files

    # ------------------------------------------------------------------
    # Worker (background thread)
    # ------------------------------------------------------------------
    def _scan_worker(self, scanner: DirectoryScanner):
        flag = scanner.cancel_flag
        try:
            scandir_stack = [scanner.root]

            # Stack is filled with directories to scan. Each iteration pops one directory,
            # lists its contents, and pushes any subdirectories onto the stack.
            # Files are collected into a list and sent back to the main thread via the queue.
            # We use a stack instead of recursion to avoid hitting Python's recursion limit on deep trees.
            # This avoids recursion depth issues and is generally faster for large trees.
            while scandir_stack and flag[0]:
                current_dir = scandir_stack.pop()
                files = []
                folders = []
                try:
                    with os.scandir(current_dir) as scandir_content:
                        for entry in scandir_content:
                            try:
                                if entry.is_dir(follow_symlinks=False):
                                    scandir_stack.append(entry.path)
                                    folders.append(entry.name)
                                elif entry.is_file(follow_symlinks=False):
                                    files.append(entry.name)
                            except OSError:
                                continue

                    files = sorted(files, key=str.lower)
                    folders = sorted(folders, key=str.lower)
                except (PermissionError, OSError):
                    continue

                with scanner.lock:
                    scanner.scanned_dir_files_folders.append((current_dir, files, folders))
        except Exception as e:  # noqa: BLE001
            with scanner.lock:
                scanner.scanned_dir_files_folders.append(("__ERROR__",str(e),[]))
        finally:
            with scanner.lock:
                scanner.scanned_dir_files_folders.append(("__DONE__", [],[]))


FiLESYSYTEM_SCANNER = FilesystemScanner()
