import tempfile
import unittest

from ridge import Store


class LiveShift(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(folder.name)

    def test_ordered_half_open_range_and_empty_bytes(self):
        self.store.put('sample', 'gamma', b'g')
        self.store.put('sample', 'alpha', b'')
        self.store.flush('sample')
        self.store.put('sample', 'beta', b'b')
        self.assertEqual(self.store.scan('sample', 'alpha', 'gamma'), [('alpha', b''), ('beta', b'b')])
        self.assertEqual(self.store.scan('sample', 'beta', 'beta'), [])

    def test_snapshot_spans_published_and_pending_rows(self):
        self.store.put('sample', 'a', b'original')
        self.store.flush('sample')
        self.store.put('sample', 'b', b'pending')
        with self.store.snapshot('sample') as snap:
            self.store.delete('sample', 'a')
            self.store.put('sample', 'b', b'new')
            self.store.flush('sample')
            self.store.compact('sample')
            self.assertEqual(snap.scan(), [('a', b'original'), ('b', b'pending')])
            self.assertEqual(self.store.scan('sample'), [('b', b'new')])
        with self.assertRaises(ValueError):
            snap.scan()

    def test_partitions_and_no_op_maintenance(self):
        self.assertFalse(self.store.flush('cal'))
        self.assertFalse(self.store.compact('sample'))
        self.store.put('cal', 'a', b'calibration')
        self.store.put('sample', 'a', b'summary')
        self.assertEqual(self.store.scan('cal'), [('a', b'calibration')])
        self.assertEqual(self.store.scan('sample'), [('a', b'summary')])

    def test_rejected_inputs_leave_view_intact(self):
        self.store.put('cal', 'valid', b'good')
        for space, key, value in [('other', 'valid', b'x'), ('cal', '', b'x'), ('cal', 'valid', None)]:
            with self.assertRaises(ValueError):
                self.store.put(space, key, value)
        self.assertEqual(self.store.scan('cal'), [('valid', b'good')])


if __name__ == '__main__':
    unittest.main()
