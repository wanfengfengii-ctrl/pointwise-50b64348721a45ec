from dataclasses import dataclass
from uuid import uuid4

from .manifest_codec import RUN_NAME
from .run_codec import pack, unpack


@dataclass(frozen=True)
class Run:
    name: str
    rows: tuple


class RunRepository:
    def __init__(self, volume):
        self.volume = volume

    def load(self, space, names):
        return tuple(Run(name, unpack(self.volume.read(name), space)) for name in names)

    def stage(self, rows):
        rows = tuple(rows)
        if not rows:
            return None
        name = f'r-{uuid4().hex}.sst'
        self.volume.atomic_write(name, pack(rows))
        return Run(name, rows)

    def remove(self, names):
        for name in names:
            self.volume.remove(name)

    def sweep(self, live):
        unused = []
        for item in self.volume.path.iterdir():
            name = item.name
            if RUN_NAME.fullmatch(name) and name not in live:
                unused.append(name)
            elif name.startswith('.') and name.endswith('.new') and RUN_NAME.fullmatch(name[1:-4]):
                unused.append(name)
        self.remove(unused)
