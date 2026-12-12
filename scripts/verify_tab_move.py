"""Exercise the installed Powr tab worker on a disposable macOS runner."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def app(*args):
    return json.loads(subprocess.check_output(["herdr-app", *args], timeout=15))


def main():
    assert os.environ.get("GITHUB_ACTIONS") == "true"
    root = Path(os.environ["HERDR_APP_HOME"])
    strip = root / "mods/switchr-sheet-tabs"
    assert "openTabMenu" in (strip / "main.js").read_text()
    assert "powr.tabDrag" in (root / "mods/spacr/main.js").read_text()
    worker = json.loads((strip / "move-worker.js").read_text().split("export default ", 1)[1].rstrip(";\n"))
    spaces = []
    try:
        for name in ["Move source", "Move target"]:
            item = app("do", "space.new", json.dumps(dict(name=name, folder=str(root), focus=False)))
            spaces.append(item["space"])
        tab = app("do", "tab.new", json.dumps(dict(name="Move probe", space=spaces[0], focus=False)))
        req = dict(machine=None, source=spaces[0], target=spaces[1], tab=tab["tab"], terminals=[tab["terminal"]])

        def read():
            return json.loads(subprocess.check_output(["hc", "get", tab["terminal"], "--json"]))

        time.sleep(1)
        before = read()
        result = json.loads(subprocess.check_output([sys.executable, "-I", "-c", worker, json.dumps(req)], timeout=15))
        assert result == {"target": spaces[1]}, result
        for _ in range(40):
            if any(s["id"] == spaces[1] and any(t["id"] == tab["tab"] and t["name"] == "Move probe"
                   for t in s["tabs"]) for s in app("ls")["spaces"]):
                break
            time.sleep(.2)
        else:
            raise AssertionError("Herdr did not display the moved tab")
        after = read()
        assert after["labels"]["herdr.space"] == spaces[1]
        assert before["pid"] == after["pid"] and before["cwd"] == after["cwd"]
        print("Mac tab transfer retained terminal, name, PID and cwd")
    finally:
        for space in spaces:
            app("do", "space.close", "--id", space, "--confirmed", "true")


if __name__ == "__main__":
    main()
