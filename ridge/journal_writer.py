from .journal_paths import ACTIVE, sealed_logs, sealed_name
from .record_codec import encode


class JournalWriter:
    def __init__(self, volume):
        self.volume = volume
        self.generation = max((number for number, _ in sealed_logs(volume.path)), default=0) + 1

    def append(self, row):
        self.volume.write(ACTIVE, encode(row), append=True)

    def rotate(self):
        active = self.volume.path / ACTIVE
        if not active.exists() or active.stat().st_size == 0:
            return None
        name = sealed_name(self.generation)
        self.volume.move(ACTIVE, name)
        self.generation += 1
        return name
