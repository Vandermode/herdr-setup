"""Update an existing Windows Reader + main-powr profile from the locked checkout."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from workspace_layout import add_workspace_tools, bind_dictate

ROOT = Path(__file__).resolve().parents[1]
APP = Path(os.environ.get("HERDR_APP_HOME", Path.home() / ".config/herdr-app")).resolve()
PREVIOUS = (
    "594b37e1e2a442a6d0e3c5518509ca0d23b87ec9",
    "4f050ad35a32c1a90c979758158e8bd6cffaef76",
    "e1a9df7f31876197216fc8aa92f4028643800fc3",
    "2c1b4f0d4be9e93e4f096f7634e3b8710bb967ec",
    "3beed35b000d3eff36abfc1b3c2b81e4d7ab6fef",
    "ba27c28e291d9217477cae9829037314d839d3f2",
)
MODS = ("workspace-tools", "file-preview", "preview-pane")


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check(folder):
    p = subprocess.run(["herdr-app", "check", folder], capture_output=True, timeout=40,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="replace")[:900])


def update(repo):
    pin = load(ROOT / "versions.json")["sources"]["herdr-reader"]["commit"]

    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args])

    def sources(rev):
        names = git("ls-tree", "-r", "--name-only", rev, *("mods/"+m for m in MODS)).decode().splitlines()
        return {n: git("show", rev+":"+n) for n in names}

    files = sources(pin)
    if not (APP / "mods/reader/renderer/remote-cache.mjs").is_file():
        raise ValueError("Install the base Reader profile first.")
    for name, content in files.items():
        f = APP / name
        if f.is_symlink() or f.parent.is_symlink():
            raise ValueError(f"Check redirected mod path {name}")
        if f.exists():
            installed = f.read_bytes().replace(b"\r\n", b"\n")
            if installed != content:
                known = (git("show", rev + ":" + name) for rev in reversed(PREVIOUS)
                         if git("ls-tree", "--name-only", rev, "--", name).strip())
                if installed not in known:
                    raise ValueError(f"Preserving local changes in {name}. Review before updating.")
    layout = "layouts/main-powr.json"
    config = load(APP / layout)
    if add_workspace_tools(config, load(ROOT / "profile/main-powr.json")):
        files[layout] = (json.dumps(config, indent=2, ensure_ascii=False)+"\n").encode()
    keys = load(APP / "keys.json")
    if bind_dictate(keys, "ctrl-shift-m"):
        files["keys.json"] = (json.dumps(keys, indent=2, ensure_ascii=False)+"\n").encode()
    changes = {name: data for name, data in files.items()
               if not (APP/name).exists() or (APP/name).read_bytes().replace(b"\r\n", b"\n") != data}
    if not changes:
        print("Already current", pin)
        return
    with tempfile.TemporaryDirectory(dir=APP, prefix="workspace-stage-") as tmp:
        stage = Path(tmp)
        for name, data in files.items():
            (stage/name).parent.mkdir(parents=True, exist_ok=True)
            (stage/name).write_bytes(data)
        for mod in MODS:
            check(stage / "mods" / mod)
        backup = APP / "backups/workspace-tools" / str(time.time_ns())
        backup.mkdir(parents=True)
        # Helpers first, entry points second, layout last.
        paths = sorted(changes, key=lambda n: (n == layout, n == "keys.json", n.endswith("main.js")))
        applied = []
        try:
            for name in paths:
                target = APP / name
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    (backup/name).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(target, backup/name)
                (stage/name).replace(target)
                applied.append(name)
            for mod in MODS:
                check(APP / "mods" / mod)
            for name, data in changes.items():
                if (APP/name).read_bytes() != data:
                    raise ValueError(f"Unexpected content after publishing {name}")
        except BaseException:
            for name in reversed(applied):
                if (backup/name).exists():
                    shutil.copy2(backup/name, APP/name)
                elif (APP/name).read_bytes() == changes[name]:
                    (APP/name).unlink()
            raise
        (backup / "updated.json").write_text(json.dumps({"reader": pin, "paths": paths}, indent=2))
        print("Installed", pin, "Backup", backup)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reader", type=Path, help="Full local checkout of the pinned Reader fork")
    update(parser.parse_args().reader.resolve())
