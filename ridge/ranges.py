def lower_bound(rows, key):
    lo, hi = 0, len(rows)
    while lo < hi:
        mid = (lo + hi) // 2
        if rows[mid].key < key:
            lo = mid + 1
        else:
            hi = mid
    return lo


def validate_bounds(start, stop):
    for bound in (start, stop):
        if bound is not None and not isinstance(bound, str):
            raise TypeError('range bounds must be strings')
    if start is not None and stop is not None and start > stop:
        raise ValueError('range start exceeds stop')


def select(rows, start, stop):
    first = 0 if start is None else lower_bound(rows, start)
    limit = len(rows) if stop is None else lower_bound(rows, stop)
    return rows[first:limit]
