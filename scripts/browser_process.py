"""Remember just the Browsr processes this helper started on macOS."""
import json
import os
from pathlib import Path
import subprocess


def started(pid):
    p = subprocess.run(["/bin/ps", "-p", str(pid), "-o", "uid=", "-o", "lstart="], capture_output=True, text=True)
    fields = p.stdout.strip().split(maxsplit=1)
    return fields[1] if len(fields) == 2 and fields[0] == str(os.getuid()) else None


def remember(state, role, pid):
    stamp = started(pid)
    if stamp:
        folder = state / "mac-processes" / role
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = folder / str(pid)
        tmp = folder / (str(pid) + ".tmp")
        tmp.write_text(json.dumps(stamp))
        tmp.replace(path)


def live(state, role):
    found = []
    for path in (state / "mac-processes" / role).glob("[0-9]*"):
        if not path.name.isdecimal():
            continue
        pid = int(path.name)
        try:
            if started(pid) == json.loads(path.read_text()):
                found.append(pid)
            else:
                path.unlink(missing_ok=True)
        except FileNotFoundError:
            pass
    return found
