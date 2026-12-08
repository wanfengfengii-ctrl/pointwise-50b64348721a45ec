from pathlib import Path

from .volume import Volume


class Layout:
    def __init__(self, root, meter=None, append_filter=None):
        self.root = Path(root)
        self.catalog = Volume(self.root)
        self.tables = Volume(self.root / 'tables')
        self.recovery = Volume(self.root / 'recovery', meter, append_filter)

    def sync(self):
        self.catalog.sync_directory()
