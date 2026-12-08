from .journal_reader import JournalReader
from .journal_writer import JournalWriter


class Journal:
    def __init__(self, volume):
        self.volume = volume
        self.reader = JournalReader(volume)
        self.writer = JournalWriter(volume)

    def append(self, row):
        self.writer.append(row)

    def recover(self):
        return self.reader.recover()

    def checkpoint(self, published_tip):
        name = self.writer.rotate()
        if name is None:
            return
        rows = self.reader.sealed(name)
        if not rows or rows[-1].seq <= published_tip:
            self.volume.remove(name)
