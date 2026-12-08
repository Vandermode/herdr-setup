"""Exercise two real Herdr tabs on a disposable macOS desktop."""
import json
import os
from pathlib import Path
import plistlib
import shlex
import signal
import subprocess
import sys
import tempfile
import time


def wait_for(read):
    until = time.monotonic() + 25
    while time.monotonic() < until:
        result = read()
        if result:
            return result
        time.sleep(0.25)
    raise AssertionError("Timed out waiting for " + read.__name__)


def main():
    label = "dev.herdr.powrpack.agent-notifications"
    job = plistlib.loads((Path.home() / "Library/LaunchAgents" / (label + ".plist")).read_bytes())
    subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{label}"], check=True, stdout=subprocess.DEVNULL)
    argv = job["ProgramArguments"][:]
    i = argv.index("--notifier") + 1
    sender = argv[i]
    diag = subprocess.run([sender, "-diagnose"], capture_output=True, text=True, timeout=20)
    assert "authorization" in diag.stdout, diag.stderr
    print(diag.stdout, flush=True)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        tap = root / "sender"
        log = root / "posted"
        tap.write_text(f"#!{sys.executable}\nimport json,sys\nwith open({str(log)!r},'a') as f: print(json.dumps(sys.argv[1:]),file=f)\n")
        tap.chmod(0o700)
        argv[i] = str(tap)
        watcher = subprocess.Popen(argv, start_new_session=True)
        try:
            test = root / "test.py"
            test.write_text("""from pathlib import Path
import sys,time
root=Path(__file__).parent
for state in ('working','blocked','working-again','idle'):
    while not (root/state).exists(): time.sleep(.1)
    for _ in range(2):
        print(chr(27)+']7501;app=codex:state='+state.split('-')[0]+chr(7), end='',flush=True)
        time.sleep(.15)
time.sleep(30)
""")
            def tab(name, command):
                subprocess.run(["herdr-app", "do", "tab.new", "--name", name, "--argv", json.dumps(command)], check=True)
            subprocess.run(["herdr-app", "do", "space.new", "--name", "Notifications", "--folder", str(root),
                            "--tab", "Notification probe", "--argv", json.dumps([sys.executable, str(test)])], check=True)
            def terminal():
                spaces = json.loads(subprocess.check_output(["herdr-app", "ls"]))["spaces"]
                return next((p["terminal"] for s in spaces for t in s["tabs"] if t.get("name") == "Notification probe"
                             for p in t["terminals"] if p.get("terminal")), None)
            address = wait_for(terminal)
            tab("Other tab", ["/bin/sleep", "75"])
            (root / "working").touch()
            def ready():
                rec = json.loads(subprocess.check_output(["hc", "get", address]))
                return (rec.get("status") or {}).get("state") == "working" and (rec.get("foreground") or {}).get("pid")
            wait_for(ready)
            def posted():
                if not log.exists():
                    return []
                return [a for line in log.read_text().splitlines() if "herdr-" + address in (a := json.loads(line))]
            (root / "blocked").touch()
            alert = wait_for(posted)[0]
            assert alert[alert.index("-title")+1] == "Codex needs input", alert
            subprocess.run(shlex.split(alert[alert.index("-execute")+1]), check=True)
            wait_for(lambda: json.loads(subprocess.check_output(["herdr-app", "status"])).get("agent") == address)
            (root / "working-again").touch()
            wait_for(ready)
            (root / "idle").touch()
            wait_for(lambda: len(posted()) >= 2)
            time.sleep(.6)
            assert [a[a.index("-title")+1] for a in posted()] == ["Codex needs input", "Codex finished a turn"]
        finally:
            os.killpg(watcher.pid, signal.SIGTERM)
            watcher.wait(timeout=5)
    print("macOS Core events, notification arguments, deduplication and click-to-focus passed.")


if __name__ == "__main__":
    main()
