import json
import tempfile
import unittest
from pathlib import Path

from ridge import Store

LEGACY = Path(__file__).resolve().parents[1] / 'fixtures' / 'legacy-v1.json'


def materialize_legacy(directory):
    root = Path(directory)
    image = json.loads(LEGACY.read_text(encoding='utf-8'))
    (root / 'catalog.json').write_text(json.dumps(image['catalog']), encoding='utf-8')
    for name, blob in image['files'].items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bytes.fromhex(blob))


class OpenShift(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = folder.name

    def test_acknowledged_unflushed_rows_survive_open(self):
        store = Store(self.path)
        first = store.put('cal', 'offset', b'-2')
        last = store.put('sample', 'point', b'17')
        self.assertGreater(last, first)
        del store
        store = Store(self.path)
        self.assertEqual(store.scan('cal'), [('offset', b'-2')])
        self.assertEqual(store.scan('sample'), [('point', b'17')])
        self.assertGreater(store.put('sample', 'next', b'18'), last)

    def test_full_compaction_and_empty_result_open(self):
        store = Store(self.path)
        store.put('sample', 'a', b'first')
        store.flush('sample')
        store.put('sample', 'a', b'second')
        store.flush('sample')
        end = store.delete('sample', 'a')
        store.flush('sample')
        self.assertEqual(store.scan('sample'), [])
        del store
        store = Store(self.path)
        self.assertEqual(store.scan('sample'), [])
        self.assertGreater(store.put('sample', 'a', b'restarted'), end)

    def test_fixed_old_directory_can_resume(self):
        materialize_legacy(self.path)
        store = Store(self.path)
        self.assertEqual(store.scan('cal'), [('legacy-offset', b'station-zero'), ('pending-offset', b'minus-2')])
        self.assertEqual(store.scan('sample'), [('archive', b'pass'), ('carry', b'held')])
        self.assertGreater(store.put('sample', 'fresh', b'next'), 6)
        store.flush('sample')
        del store
        store = Store(self.path)
        self.assertEqual(store.scan('sample'), [('archive', b'pass'), ('carry', b'held'), ('fresh', b'next')])


if __name__ == '__main__':
    unittest.main()
