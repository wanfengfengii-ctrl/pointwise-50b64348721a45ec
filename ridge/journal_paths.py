import re

ACTIVE = 'active.wal'
SEALED = re.compile(r'log-([0-9]{20})\.wal\Z')


def sealed_logs(path):
    files = []
    for candidate in path.iterdir():
        match = SEALED.fullmatch(candidate.name)
        if match is not None:
            files.append((int(match[1]), candidate.name))
    return sorted(files)


def sealed_name(generation):
    return f'log-{generation:020d}.wal'
