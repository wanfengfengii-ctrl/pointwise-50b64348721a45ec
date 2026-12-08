from .manifest_codec import Manifest, decode, encode

CATALOG = 'catalog.json'


class Catalog:
    def __init__(self, volume):
        self.volume = volume
        if (volume.path / CATALOG).exists():
            self.state = decode(volume.read(CATALOG))
        else:
            self.state = Manifest.empty()
            volume.atomic_write(CATALOG, encode(self.state))

    def publish(self, space, roots, tip):
        selection = dict(self.state.roots)
        selection[space] = tuple(roots)
        state = Manifest(max(tip, self.state.tip), selection)
        self.volume.atomic_write(CATALOG, encode(state))
        self.state = state
        return state
