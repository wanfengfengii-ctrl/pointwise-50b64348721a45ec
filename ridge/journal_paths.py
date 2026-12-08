import re

# Legacy shared journal from the old shift format.
ACTIVE = 'active.wal'
SEALED = re.compile(r'log-([0-9]{20})\.wal\Z')

# Journals written by this version are kept per space so that a slow
# publication in one space cannot pin down rows (or whole files) belonging
# to the other space.
SPACE_SEALED = re.compile(r'(cal|sample)-log-([0-9]{20})\.wal\Z')


def sealed_logs(path):
    files = []
    for candidate in path.iterdir():
        match = SEALED.fullmatch(candidate.name)
        if match is not None:
            files.append((int(match[1]), candidate.name))
    return sorted(files)


def sealed_name(generation):
    return f'log-{generation:020d}.wal'


def space_active(space):
    return f'{space}-active.wal'


def space_sealed_logs(path, space):
    files = []
    for candidate in path.iterdir():
        match = SPACE_SEALED.fullmatch(candidate.name)
        if match is not None and match[1] == space:
            files.append((int(match[2]), candidate.name))
    return sorted(files)


def space_sealed_name(space, generation):
    return f'{space}-log-{generation:020d}.wal'
