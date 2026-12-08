import argparse
import hashlib
import json
import sys
import tempfile
import traceback
import unittest
from pathlib import Path

from fault_fixture import Pauses, TearNext, WAIT, background, stop_at_checkpoint
from ridge import Store
from ridge.footprint import Footprint
from ridge.volume import ShortWrite

MIB = 1024 * 1024
ROUNDS = 16
MARKER = 'WAL_HANDOFF_BUSINESS_FAILURE'
CASES = ('paused-reopen', 'stale-delete', 'handoff-before', 'handoff-after', 'torn-tail')


def summary(index):
    return hashlib.shake_256(str(index).encode('ascii')).digest(MIB)


def calibration(index):
    return bytes((65 + index,)) * 1024


def check(condition, description, issues):
    if not condition:
        issues.append(description)


def paused_workload(path):
    pauses = Pauses()
    meter = Footprint(Path(path) / 'recovery')
    store = Store(path, observer=pauses, meter=meter)
    issues = []
    before = [('alpha', b'reference'), ('old', b'before')]
    store.put('sample', 'old', b'before')
    store.put('sample', 'alpha', b'reference')
    store.flush('sample')
    store.put('cal', 'initial', calibration(0))
    cal_gate = pauses.next('before_publish', 'cal')
    cal_write = background(store.flush, 'cal')
    cal_gate.wait()
    completed = 0
    with store.snapshot('sample') as pinned:
        for index in range(ROUNDS):
            if index:
                store.put('cal', f'offset/{index:02d}', calibration(index))
            store.put('sample', 'signal', summary(index))
            if store.flush('sample'):
                completed += 1
            if index == 0:
                compact_gate = pauses.next('before_publish', 'sample')
                compact = background(store.compact, 'sample')
                compact_gate.wait()
                try:
                    store.delete('sample', 'old')
                    check(pinned.scan('alpha', 'signal') == before, 'snapshot changed during compaction', issues)
                finally:
                    compact_gate.release()
                compact.result(WAIT)
            check(pinned.scan() == before, f'snapshot changed in round {index + 1}', issues)
    check(store.scan('sample') == [('alpha', b'reference'), ('signal', summary(ROUNDS - 1))],
          'new sample scan differs from confirmed writes', issues)
    if cal_write.done():
        cal_write.result()
        raise RuntimeError('calibration publisher escaped its fixture gate')
    return {'rounds': completed, 'peak_bytes': meter.peak, 'online_issues': issues}


def deletion_workload(path, case):
    pauses = Pauses()
    store = Store(path, observer=pauses)
    store.put('sample', 'old', b'original')
    gate = pauses.next('before_publish', 'sample')
    first = background(store.flush, 'sample')
    gate.wait()
    try:
        store.put('cal', 'offset', b'live')
    finally:
        gate.release()
    first.result(WAIT)
    store.put('sample', 'anchor', b'other')
    store.flush('sample')
    store.delete('sample', 'old')
    if case in ('handoff-before', 'handoff-after'):
        phase = 'before_publish' if case == 'handoff-before' else 'after_publish'
        final = pauses.next(phase, 'sample')
        background(store.flush, 'sample')
        final.wait()
        return {'phase': phase}
    store.flush('sample')
    issues = []
    check(store.scan('sample') == [('anchor', b'other')], 'deleted key visible before stopping', issues)
    return {'phase': 'after_flush', 'online_issues': issues}


def torn_workload(path):
    tear = TearNext()
    store = Store(path, append_filter=tear)
    store.put('cal', 'offset', b'kept')
    store.put('sample', 'steady', b'acknowledged')
    tear.armed = True
    try:
        store.put('sample', 'partial', b'never visible')
    except ShortWrite:
        return {'partial_record': 'partial'}
    raise RuntimeError('fixture did not interrupt the final append')


def workload(path, case):
    if case == 'paused-reopen':
        return paused_workload(path)
    if case == 'torn-tail':
        return torn_workload(path)
    return deletion_workload(path, case)


def verify_reopen(case, path, report):
    store = Store(path)
    cal, sample = store.scan('cal'), store.scan('sample')
    issues = list(report.get('online_issues', ()))
    if case == 'paused-reopen':
        expected_cal = [('initial', calibration(0))]
        expected_cal += [(f'offset/{index:02d}', calibration(index)) for index in range(1, ROUNDS)]
        check(cal == expected_cal, 'acknowledged calibration records missing or changed', issues)
        check(sample == [('alpha', b'reference'), ('signal', summary(ROUNDS - 1))],
              'reopened sample result differs from confirmed writes', issues)
        check(report['rounds'] == ROUNDS, 'sample rounds incomplete', issues)
        check(report['peak_bytes'] <= 4 * MIB, 'recovery volume exceeded 4 MiB', issues)
    elif case == 'torn-tail':
        check(cal == [('offset', b'kept')], 'confirmed calibration missing after short append', issues)
        check(sample == [('steady', b'acknowledged')], 'short append visible or earlier sample lost', issues)
        store.put('sample', 'next', b'new')
        del store
        reopened = Store(path)
        check(reopened.scan('sample') == [('next', b'new'), ('steady', b'acknowledged')],
              'valid append after reopening a short tail did not survive', issues)
    else:
        check(cal == [('offset', b'live')], 'confirmed calibration offset missing or changed', issues)
        check('old' not in dict(sample), 'deleted sample key became visible on reopen', issues)
        check(dict(sample).get('anchor') == b'other', 'confirmed sample anchor missing or changed', issues)
        check(set(dict(sample)) <= {'anchor', 'old'}, 'unexpected sample keys on reopen', issues)
    return issues, {'cal_keys': [key for key, _ in cal], 'sample_keys': [key for key, _ in sample]}


def run_case(case):
    try:
        with tempfile.TemporaryDirectory(prefix='vibration-shift-') as path:
            report, exitcode = stop_at_checkpoint(workload, path, case)
            issues, observed = verify_reopen(case, path, report)
    except Exception:
        print(f'{case}: fixture or I/O error', file=sys.stderr)
        traceback.print_exc()
        return 2
    print(json.dumps({'case': case, 'process_exit': exitcode, **report, **observed, 'issues': issues}, sort_keys=True))
    if issues:
        print(f'{MARKER}: {case}: ' + ' | '.join(issues), flush=True)
        return 1
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', choices=CASES + ('all',), default='paused-reopen')
    case = parser.parse_args().case
    if case != 'all':
        return run_case(case)
    suite = unittest.defaultTestLoader.discover(str(Path(__file__).resolve().with_name('tests')))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    codes = [run_case(name) for name in CASES]
    return max([0 if result.wasSuccessful() else 1, *codes])


if __name__ == '__main__':
    raise SystemExit(main())
