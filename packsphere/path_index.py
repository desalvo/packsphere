"""Incremental, case-sensitive inventory of previously validated relative file paths."""


class FileIndex:
    """Directories map components to subdirectories. None marks a file."""

    def __init__(self):
        self.root = {}
        self.count = 0

    def add(self, relative: str) -> bool:
        """Reject duplicate names and file/directory conflicts in either insertion order."""
        *parents, name = relative.split("/")
        node = self.root
        for part in parents:
            node = node.setdefault(part, {})
            if node is None:
                return False
        if name in node:
            return False
        node[name] = None
        self.count += 1
        return True
