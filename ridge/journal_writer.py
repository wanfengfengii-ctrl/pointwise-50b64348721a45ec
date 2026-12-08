from .journal_paths import space_active, space_sealed_logs, space_sealed_name
from .record_codec import encode


class JournalWriter:
    def __init__(self, volume, space):
        self.volume = volume
        self.space = space
        self.generation = max(
            (number for number, _ in space_sealed_logs(volume.path, space)),
            default=0,
        ) + 1

    def append(self, row):
        self.volume.write(space_active(self.space), encode(row), append=True)

    def rotate(self):
        active = self.volume.path / space_active(self.space)
        if not active.exists() or active.stat().st_size == 0:
            return None
        name = space_sealed_name(self.space, self.generation)
        self.volume.move(space_active(self.space), name)
        self.generation += 1
        return name
