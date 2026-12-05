"""Build the pinned Powr helper for this Mac without installing Linux services."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def prepare(source, store, browser):
    revision = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--short=12", "HEAD"], text=True).strip()
    dest = store / "powr" / revision
    if dest.is_dir():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temporary:
        tree = Path(temporary) / "powr"
        shutil.copytree(source, tree, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        shutil.copy2(ROOT / "scripts/browser_process.py", tree / "browser_process.py")
        path = tree / "bridge.py"
        code = path.read_text()
        def replace(old, new):
            nonlocal code
            if code.count(old) != 1:
                raise ValueError(f"Unsupported Powr revision at {old!r}")
            code = code.replace(old, new)
        replace("import contextlib", "import browser_process\nimport contextlib")
        replace('    for name in CHROMIUM_NAMES:', '    if not override:\n        return ' + json.dumps(str(browser)) + '\n    for name in CHROMIUM_NAMES:')
        replace('    me = os.getpid()\n    found = []\n    for entry in proc_root.iterdir():',
                '    return browser_process.live(STATE_DIR, "watcher")\n')
        # Replace the two Linux process enumerators as complete function bodies.
        start = code.index('    return browser_process.live(STATE_DIR, "watcher")')
        end = code.index('\ndef stop_watchers()', start)
        code = code[:start] + '    return browser_process.live(STATE_DIR, "watcher")\n\n' + code[end:]
        start = code.index('def browser_pids(')
        end = code.index('\ndef quit_browser()', start)
        code = code[:start] + 'def browser_pids():\n    return browser_process.live(STATE_DIR, "browser")\n\n' + code[end:]
        replace('        subprocess.Popen(\n            [sys.executable, str(ROOT / "bridge.py"), "--app", "watch"],',
                '        child = subprocess.Popen(\n            [sys.executable, str(ROOT / "bridge.py"), "--app", "watch"],')
        replace('    except OSError as error:\n        print(f"Browsr could not start its watcher',
                '        browser_process.remember(STATE_DIR, "watcher", child.pid)\n    except OSError as error:\n        print(f"Browsr could not start its watcher')
        replace('    subprocess.Popen([\n        chromium,', '    child = subprocess.Popen([\n        chromium,')
        replace('    log.close()\n\n\ndef wait_for_bridge', '    log.close()\n    browser_process.remember(STATE_DIR, "browser", child.pid)\n\n\ndef wait_for_bridge')
        start = code.index('    hyprctl = ', code.index('def show_window():'))
        end = code.index('\n\nclass HerdrLink:', start)
        code = code[:start] + ('    if not browser_pids():\n        return False\n'
                '    return subprocess.run(["/usr/bin/open", "-a", str(Path(find_chromium()).parents[2])]).returncode == 0\n\n') + code[end:]
        path.write_text(code)
        compile(code, str(path), "exec")
        tree.rename(dest)
    return dest
