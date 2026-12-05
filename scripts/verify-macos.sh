#!/bin/bash
# Test the normal entry point with an empty Herdr profile on a disposable Mac.
set -euo pipefail
export HERDR_APP_HOME="$RUNNER_TEMP/herdr-profile"
export HC_HOME="$RUNNER_TEMP/herdr-core"
export PATH="$HOME/.local/bin:$PATH"
./install-macos.sh
herdr-app status
cli="$HOME/.local/share/herdr-setup/powr/$(git rev-parse --short=12 HEAD)"
python3 "$cli/switchr.py" list --no-usage --json >"$RUNNER_TEMP/accounts.json"
python3 - "$RUNNER_TEMP/accounts.json" <<'PY'
import json, sys
rows=json.load(open(sys.argv[1]))
if isinstance(rows,dict):
    rows=rows["accounts"]
assert any(r["kind"]=="codex" and r["name"]=="secondary" and r["pending"] for r in rows),rows
PY
for exe in gh agy claude codex; do "$exe" --version; done
herdr-app do mod.open --name remote-control
herdr-app do mod.open --name remote-control
python3 "$cli/bridge.py" --app launch
python3 "$cli/bridge.py" --app status > "$RUNNER_TEMP/browser.json"
python3 - "$RUNNER_TEMP/browser.json" <<'PY'
import json,sys
status=json.load(open(sys.argv[1]))
assert status["bridge"],status
PY
./install-macos.sh
python3 - <<'PY'
import json, os, subprocess
from pathlib import Path
profile=Path(os.environ["HERDR_APP_HOME"])
status=json.loads(subprocess.check_output(["herdr-app","status"]))
assert status["layout"]=="main-powr",status
assert not status.get("errors"),status["errors"]
assert json.loads((profile/"settings.json").read_text())["zoom"]==1.2
assert json.loads((profile/"shared.json").read_text())["powr.modules"]["switchr"]
assert (profile/"mods/md-files/main.js").is_file()
PY
