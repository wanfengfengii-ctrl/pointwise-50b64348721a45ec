from .journal_reader import JournalReader
from .journal_paths import space_sealed_logs
from .journal_writer import JournalWriter
from .records import SPACES


class Journal:
    def __init__(self, volume):
        self.volume = volume
        self.reader = JournalReader(volume)
        self.writers = {space: JournalWriter(volume, space) for space in SPACES}

    def append(self, row):
        self.writers[row.space].append(row)

    def recover(self):
        return self.reader.recover()

    def rotate(self, space):
        """Seal the space's active log so the rows published next are fixed."""
        return self.writers[space].rotate()

    def checkpoint(self, space, published_tip):
        """Drop sealed logs whose every row is already published.

        Each sealed log belongs to a single space, so publication in another
        space can never make this space's acknowledged rows removable.
        """
        for _, name in space_sealed_logs(self.volume.path, space):
            rows = self.reader.sealed(name)
            if all(row.space == space and row.seq <= published_tip for row in rows):
                self.volume.remove(name)

    def reconcile(self, tips):
        for space in SPACES:
            self.checkpoint(space, tips[space])
