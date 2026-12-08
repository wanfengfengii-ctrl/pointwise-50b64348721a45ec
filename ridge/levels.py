from .merge import live


class LevelPolicy:
    def __init__(self, young_run_limit=2):
        self.young_run_limit = young_run_limit

    def flush(self, published, pending):
        if len(published) < self.young_run_limit:
            return published, pending
        views = tuple(run.rows for run in published) + (pending,)
        return (), tuple(live(views))

    def compact(self, published):
        return (), tuple(live(tuple(run.rows for run in published)))
