from heapq import merge
from itertools import groupby
from operator import attrgetter

BY_KEY = attrgetter('key')
BY_SEQUENCE = attrgetter('seq')


def latest(views):
    ordered = merge(*views, key=BY_KEY)
    for _, versions in groupby(ordered, key=BY_KEY):
        yield max(versions, key=BY_SEQUENCE)


def live(views):
    return (row for row in latest(views) if row.value is not None)
