"""Smoke-test the pinned preview in a disposable macOS runner, never a personal profile."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from desktop_preview import expired, unpack_preview
from install import checkout, run


def verify(binary, folder):
    profile = folder / "profile"
    profile.mkdir()
    (profile / "settings.json").write_text(json.dumps({"appearance": "light", "updates": "off"}))
    (profile / "shared.json").write_text(json.dumps({"layout": "main", "frame.welcomed": "main"}))
    # Without XDG_RUNTIME_DIR, Core repeats the session name inside the
    # state directory. A macOS holder socket has only 103 bytes for its path.
    env = dict(os.environ, HERDR_APP_HOME=str(profile), HC_SESSION="test-m",
               XDG_RUNTIME_DIR=str(folder),
               XDG_STATE_HOME=str(folder / "state"), XDG_CONFIG_HOME=str(folder / "config"),
               HERDR_APP_NO_UPDATE="1", HERDR_APP_NO_SOUND="1")
    env.pop("HC_SOCKET", None)
    assert len(os.fsencode(folder / "herdr-core/test-m.holder.01234567.sock")) <= 103

    def call(*args, timeout=15):
        return subprocess.check_output(args, env=env, timeout=timeout, text=True)

    def desktop(*args):
        result = json.loads(call(binary, *args))
        assert not result.get("error") and not result.get("errors"), result
        return result

    run("hc", "server", "start", env=env, timeout=15)
    proc = subprocess.Popen([binary], env=env)
    try:
        for _ in range(100):
            if ((profile / "herdr-app.sock").exists() and
                    subprocess.run([binary, "status"], env=env, capture_output=True, timeout=8).returncode == 0):
                break
            assert proc.poll() is None
            time.sleep(.2)
        else:
            raise RuntimeError("The isolated desktop did not become ready")
        assert not desktop("status").get("space")
        sample = r"""printf '\033[?1049h\033[2J\033[H\033]7501;state=idle:app=codex\007'
cat <<'END'
  Before the equation

  \[
  \epsilon(x,y,z)
  \xrightarrow{\text{encode}}
  M_\ell
  \xrightarrow{\text{apply operator}}
  E_{\ell+1}
  \xrightarrow{\text{read out}}
  J_{\rm out}
  \]

  After the equation
END
exec sleep 90"""
        spec = {"name": "Equations", "folder": str(folder), "argv": ["/bin/sh", "-c", sample]}
        terminal = desktop("do", "space.new", json.dumps(spec))["terminal"]
        for _ in range(50):
            if desktop("status").get("agent") == terminal:
                break
            time.sleep(.2)
        assert desktop("status")["agent"] == terminal
        source = call("hc", "read", "--lines", "50", terminal)
        assert r"\rm out" in source and source.count(r"\xrightarrow") == 3
        snapshots = []
        for enabled in [True, False, True]:
            settings = {"appearance": "light", "terminal_math": enabled, "updates": "off"}
            (profile / "settings.json").write_text(json.dumps(settings))
            time.sleep(1.5)
            image = folder / f"screen-{len(snapshots)}.png"
            call(binary, "shot", image, timeout=35)
            snapshots.append(image)
            assert call("hc", "read", "--lines", "50", terminal) == source
        # Compare only the formula area, below the header and above the prompt.
        swift = folder / "check.swift"
        swift.write_text("""
import AppKit
let frames = CommandLine.arguments.dropFirst().map {
    NSBitmapImageRep(data: try! Data(contentsOf: URL(fileURLWithPath: $0)))!
}
func changes(_ a: NSBitmapImageRep, _ b: NSBitmapImageRep) -> Int {
    precondition(a.pixelsWide == b.pixelsWide && a.pixelsHigh == b.pixelsHigh)
    var n = 0
    for y in stride(from: a.pixelsHigh / 6, to: a.pixelsHigh / 2, by: 2) {
        for x in stride(from: a.pixelsWide / 5, to: a.pixelsWide * 3 / 4, by: 2) {
            if a.colorAt(x: x, y: y) != b.colorAt(x: x, y: y) { n += 1 }
        }
    }
    return n
}
let toggled = changes(frames[0], frames[1])
let restored = changes(frames[0], frames[2])
print("Source pixels changed", toggled, "after restoring math", restored)
precondition(toggled > 80 && restored * 3 < toggled)
""")
        run("swift", swift, *snapshots, timeout=100)
    finally:
        try:
            if proc.poll() is None:
                stopped = subprocess.run([binary, "do", "app.quit"], env=env, timeout=10)
                if stopped.returncode == 0:
                    proc.wait(timeout=10)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)
            run("hc", "server", "stop", env=env, timeout=15)


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_OS") != "macOS":
        raise SystemExit("Only run in disposable macOS CI.")
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as tmp:
        folder = Path(tmp)
        if expired("macos-aarch64"):
            print("Pinned preview artifact expired. Use --build-preview for a source build.")
            return
        binary = unpack_preview("macos-aarch64", folder)
        os.environ.pop("GH_TOKEN", None)
        run(checkout("herdr-app") / "scripts/install-preview-macos", "--binary", binary)
        verify(Path.home() / "Applications/Herdr Preview.app/Contents/MacOS/Herdr", folder)


if __name__ == "__main__":
    main()
