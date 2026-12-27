#!/bin/bash
# Test the normal entry point with an empty Herdr profile on a disposable Mac.
set -euo pipefail
export HERDR_APP_HOME="$RUNNER_TEMP/herdr-profile"
export HC_HOME="$RUNNER_TEMP/herdr-core"
export PATH="$HOME/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
# Synthetic, offline route in the disposable runner profile. No SSH or user keys.
test "$GITHUB_ACTIONS" = true
python3 -B scripts/verify_desktop_preview.py
mkdir -p "$HERDR_APP_HOME/data/workspace-tools"
(set -C; printf '%s\n' '[{"name":"ORIX","on":"fixture","host":"login.invalid"}]' > "$HERDR_APP_HOME/data/workspace-tools/routes.json")
./install-macos.sh
herdr-app status
reader_pin=$(python3 -c 'import json; print(json.load(open("versions.json"))["sources"]["herdr-reader"]["commit"][:12])')
node --test --test-name-pattern='Slurm|scheduler|queue totals|configured cluster|routes|cluster tabs|local SSH' \
  "$HOME/.local/share/herdr-setup/src/herdr-reader-$reader_pin/tests/workspace-tools.test.mjs"
node --test "$HOME/.local/share/herdr-setup/src/herdr-reader-$reader_pin/tests/preview-clicks.test.mjs"
python3 -I "$HOME/.local/share/herdr-setup/src/herdr-reader-$reader_pin/tests/transfer-core.py"
cli="$HOME/.local/share/herdr-setup/powr/$(git rev-parse --short=12 HEAD)"
cmp "$cli/mods/powr/switchr-machine.js" "$HERDR_APP_HOME/mods/powr/switchr-machine.js"
node --test "$cli/tests/switchr-machine.test.mjs" "$cli/tests/agent-copy-menu.test.mjs"
python3 "$cli/tests/test_macos_notifications.py"
python3 scripts/verify_mac_notifications.py
python3 scripts/verify_tab_move.py
python3 "$cli/switchr.py" list --no-usage --json >"$RUNNER_TEMP/accounts.json"
python3 - "$RUNNER_TEMP/accounts.json" <<'PY'
import json, sys
rows=json.load(open(sys.argv[1]))
if isinstance(rows,dict):
    rows=rows["accounts"]
assert any(r["kind"]=="codex" and r["name"]=="secondary" and r["pending"] for r in rows),rows
PY
for exe in gh agy claude codex grok; do "$exe" --version; done
herdr-app do mod.open --name remote-control
herdr-app do mod.open --name remote-control
python3 "$cli/bridge.py" --app launch
python3 "$cli/bridge.py" --app status > "$RUNNER_TEMP/browser.json"
python3 - "$RUNNER_TEMP/browser.json" <<'PY'
import json,sys
status=json.load(open(sys.argv[1]))
assert status["bridge"],status
PY
node --input-type=module - <<'JS'
import assert from 'node:assert/strict';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const profile = process.env.HERDR_APP_HOME;
const {render} = await import(pathToFileURL(path.join(profile, 'mods/reader/renderer/render.mjs')));
const blocks = await render({root:profile, file:path.join(profile, 'example.md'),
  text: ['# Smoke test', '```mermaid', 'flowchart LR', ' A-->B', '```'].join('\n')});
assert.ok(blocks.some(b => b.type === 'image'), JSON.stringify(blocks));
JS
python3 - <<'PY'
import json, os
from pathlib import Path
profile=Path(os.environ["HERDR_APP_HOME"])
p=profile/"settings.json"
settings=json.loads(p.read_text())
assert settings["zoom"]==1.2
assert settings["minimum_contrast"]==4.5
settings["font_ligatures"]=True
settings["minimum_contrast"]=3.0
p.write_text(json.dumps(settings))
PY
python3 "$cli/switchr.py" add codex custom
./install-macos.sh
python3 "$cli/switchr.py" list --no-usage --json | python3 -c 'import json,sys; assert any(a["name"]=="custom" and a["pending"] for a in json.load(sys.stdin))'
python3 - <<'PY'
import json, os, subprocess
from pathlib import Path
profile=Path(os.environ["HERDR_APP_HOME"])
status=json.loads(subprocess.check_output(["herdr-app","status"]))
assert status["layout"]=="main-powr",status
assert not status.get("errors"),status["errors"]
assert json.loads((profile/"settings.json").read_text())["zoom"]==1.2
assert json.loads((profile/"settings.json").read_text())["font_ligatures"] is True
assert json.loads((profile/"settings.json").read_text())["minimum_contrast"]==3.0
assert json.loads((profile/"shared.json").read_text())["powr.modules"]["switchr"]
assert (profile/"mods/md-files/main.js").is_file()
PY
python3 - <<'PY'
import json, os, subprocess, time
from pathlib import Path
app = Path(os.environ['HERDR_APP_HOME'])
layout = json.loads((app / 'layouts/main-powr.json').read_text())
assert layout['link_handlers'].index('file-preview') < layout['link_handlers'].index('workspace-tools')
def walk(node):
    yield node
    for child in node.get('children', []):
        yield from walk(child)
nodes = {n['id']: n for n in walk(layout) if 'id' in n}
assert nodes['main']['content']['pane']['header']['content']['mod'] == 'preview-pane'
assert nodes['document-preview']['content'] == {'mod':'file-preview','props':{'docked':True}}
assert os.access(app / 'mods/file-preview/render-mac', os.X_OK)
assert nodes['workspace-tools']['content'] == {'mod':'workspace-tools','props':{'sidebar':True}}
tools = json.loads((app/'mods/workspace-tools/mod.json').read_text())
jobs = next(p for p in tools['palette'] if p['title'] == 'Slurm Jobs')
assert 'orix' in jobs['words'].lower().split()
assert jobs['command'] == 'mod.open' and jobs['args']['name'] == 'workspace-tools'
assert tools['overlay']['props']['tool'] == 'jobs'
preview = json.loads((app/'mods/file-preview/mod.json').read_text())
assert preview['overlay']['layout']['content'] == {'mod':'workspace-tools','props':{'tool':'transfer'}}
for name in ('transfer.py', 'remote.py', 'voice.py', 'jobs.js', 'link.js', 'setup-voice.sh'):
    assert (app/'mods/workspace-tools'/name).is_file()
for mod in ['file-preview', 'preview-pane', 'workspace-tools']:
    subprocess.run(['herdr-app','check', app/'mods'/mod],check=True)
state = json.loads((app/'layouts/.state/main-powr.json').read_text())
assert state['nodes']['workspace-tools']['size']['px'] > 100, 'Jobs did not expand from the configured route'
keys = json.loads((app/'keys.json').read_text())
assert keys['global']['cmd-shift-p'] == 'app.palette'
def desktop(*args):
    return json.loads(subprocess.check_output(['herdr-app', *args], timeout=12))
def check_dialog(command, args, expected):
    desktop('do', command, json.dumps(args))
    try:
        time.sleep(0.5)
        status = desktop('status')
        assert expected in status['overlays'] and not status['errors'], status
    finally:
        desktop('do','overlay.close')
desktop('do','layout.hide','--id','sidebar')
try:
    check_dialog(keys['global']['cmd-shift-p'], {}, 'frame-palette')
    check_dialog(jobs['command'], jobs['args'], 'workspace-tools')
    download = next(p for p in preview['palette'] if p['title'] == 'Download from a machine')
    check_dialog(download['command'], download['args'], 'layout')
finally:
    desktop('do','layout.show','--id','sidebar')
print("PASS: configured queue, Mac palette, Jobs and Transfers with the sidebar hidden")
PY
