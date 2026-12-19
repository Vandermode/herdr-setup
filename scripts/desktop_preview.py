"""Verify native preview packages and install the Windows launcher side by side."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / "versions.json").read_text(encoding="utf-8"))
REVISION = LOCK["sources"]["herdr-app"]["commit"]
REPO = "Vandermode/herdr-app"


def expired(platform):
    deadline = LOCK["desktop_preview"][platform]["expires_at"]
    return datetime.now(timezone.utc) >= datetime.fromisoformat(deadline.replace("Z", "+00:00"))


def unpack_preview(platform, folder, archive=None):
    """Only unpack the known files after verifying the entire pinned ZIP."""
    spec = LOCK["desktop_preview"][platform]
    if archive is None:
        if expired(platform):
            recovery = "--preview-archive or --build-preview" if platform == "macos-aarch64" else "--archive"
            raise SystemExit(f"The pinned GitHub artifact has expired. Use {recovery}.")
        archive = folder / "preview.zip"
        api = f"repos/{REPO}/actions/artifacts/{spec['artifact']}/zip"
        with archive.open("xb") as stream:
            subprocess.run(["gh", "api", api], stdout=stream, check=True, timeout=240,
                           env=dict(os.environ, GH_PROMPT_DISABLED="1", GH_HOST="github.com"))
    if archive.stat().st_size > 250 * 1024 * 1024:
        raise ValueError("Unexpected preview package size")
    digest = hashlib.sha256()
    executable = "herdr-app.exe" if platform == "windows-x86_64" else "herdr-app"
    with archive.open("rb") as data:
        for chunk in iter(lambda: data.read(1024 * 1024), b""):
            digest.update(chunk)
        if digest.hexdigest() != spec["sha256"]:
            raise ValueError("Unexpected preview archive checksum")
        with zipfile.ZipFile(data) as z:
            if z.read("REVISION").decode("ascii").strip() != REVISION:
                raise ValueError("Preview is for another desktop revision")
            for name in (executable, "LICENSE", "THIRD-PARTY-NOTICES", "REVISION"):
                with z.open(name) as source, (folder / name).open("xb") as target:
                    shutil.copyfileobj(source, target)
    binary = folder / executable
    if platform == "macos-aarch64":
        binary.chmod(0o755)
    return binary


# Use only the current user's Start menu. Refuse unrelated or customized links.
LINK_PATHS = r"""
$ErrorActionPreference = 'Stop'
$root = $env:HERDR_PREVIEW_ROOT
$menu = $env:HERDR_PREVIEW_MENU
$official = Join-Path $root 'herdr-app\herdr-app.exe'
$preview = $env:HERDR_PREVIEW_EXE
$app = Join-Path $menu 'Herdr.lnk'
$alternate = Join-Path $menu 'Herdr Preview.lnk'
$backup = Join-Path $menu 'Herdr Official.lnk'
$shell = New-Object -ComObject WScript.Shell
function Test-HerdrPreviewTarget($link) {
    $base = (Join-Path $root 'Herdr Preview') + '\'
    return $link.TargetPath.StartsWith($base, [StringComparison]::OrdinalIgnoreCase) -and
        $link.TargetPath.Substring($base.Length) -match '^[0-9a-f]{12}\\herdr-app\.exe$'
}
"""
SHORTCUTS = r"""
if (Test-Path -LiteralPath $alternate) {
    $existing = $shell.CreateShortcut($alternate)
    if (!(Test-HerdrPreviewTarget $existing) -or $existing.Arguments) { throw "Preserving $alternate" }
}
if ($env:HERDR_PREVIEW_DEFAULT -eq '1') {
    if (!(Test-Path -LiteralPath $app) -or !(Test-Path -LiteralPath $official)) { throw 'Install Herdr first.' }
    $link = $shell.CreateShortcut($app)
    if (($link.TargetPath -ne $official -and !(Test-HerdrPreviewTarget $link)) -or $link.Arguments) { throw "Preserving $app" }
    if (Test-Path -LiteralPath $backup) {
        $original = $shell.CreateShortcut($backup)
        if ($original.TargetPath -ne $official -or $original.Arguments) { throw "Preserving $backup" }
    } elseif ($link.TargetPath -eq $official) {
        Copy-Item -LiteralPath $app -Destination $backup
    } else {
        throw 'The original launcher is missing.'
    }
}
$entry = $shell.CreateShortcut($alternate)
$entry.TargetPath = $preview
$entry.WorkingDirectory = $env:USERPROFILE
$entry.Description = 'Herdr Preview with native math in Codex'
$entry.Save()
if ($env:HERDR_PREVIEW_DEFAULT -eq '1') {
    $link.TargetPath = $preview
    $link.Save()
}
"""


def update_links(root, menu, script, binary="", use_for_herdr=False):
    for name in ("Herdr.lnk", "Herdr Official.lnk", "Herdr Preview.lnk"):
        if (menu / name).is_symlink():
            raise ValueError(f"Preserving redirected shortcut {name}")
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    subprocess.run([powershell, "-NoProfile", "-NonInteractive", "-Command", LINK_PATHS + script], check=True,
                   env=dict(os.environ, HERDR_PREVIEW_ROOT=str(root), HERDR_PREVIEW_MENU=str(menu),
                            HERDR_PREVIEW_EXE=str(binary), HERDR_PREVIEW_DEFAULT=str(int(use_for_herdr))),
                   creationflags=subprocess.CREATE_NO_WINDOW)


def windows(root, menu, archive, use_for_herdr):
    parent = root / "Herdr Preview"
    parent.mkdir(parents=True, exist_ok=True)
    dest = parent / REVISION[:12]
    if parent.resolve() != root.resolve() / parent.name or dest.resolve() != parent.resolve() / dest.name:
        raise ValueError("Preserving a redirected preview folder")
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        stage = Path(tmp) / "verified"
        stage.mkdir()
        binary = unpack_preview("windows-x86_64", stage, archive)
        if archive is None:
            (stage / "preview.zip").unlink()
        if dest.exists():
            if {f.name for f in dest.iterdir()} != {f.name for f in stage.iterdir()}:
                raise ValueError(f"Preserving an unrecognized preview folder at {dest}")
            for f in stage.iterdir():
                installed = dest / f.name
                if installed.is_symlink() or installed.read_bytes() != f.read_bytes():
                    raise ValueError(f"Preserving local changes at {installed}")
        else:
            stage.rename(dest)
    update_links(root, menu, SHORTCUTS, dest / binary.name, use_for_herdr)
    print("Installed Herdr Preview", REVISION, "at", dest)


def restore(root, menu):
    if not all((menu / name).is_file() for name in ("Herdr Official.lnk", "Herdr.lnk")):
        raise ValueError("Both the current and original Herdr shortcuts must exist")
    # Only reverse the launcher replacement we made. Leave Preview installed.
    script = r"""
$saved = $shell.CreateShortcut($backup)
$current = $shell.CreateShortcut($app)
if ($saved.TargetPath -ne $official -or $saved.Arguments -or !(Test-Path -LiteralPath $official)) { throw 'Check Herdr Official first.' }
if ($current.TargetPath -eq $official) { return }
if (!(Test-HerdrPreviewTarget $current) -or $current.Arguments) { throw "Preserving $app" }
Copy-Item -LiteralPath $backup -Destination $app -Force
"""
    update_links(root, menu, script)
    print("Restored the original Herdr launcher")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--use-for-herdr", action="store_true", help="Keep Herdr Official and point Herdr at Preview")
    action.add_argument("--restore", action="store_true", help="Restore the saved Herdr shortcut")
    parser.add_argument("--archive", type=Path, help="Local copy of the pinned Windows artifact ZIP")
    args = parser.parse_args()
    if sys.platform != "win32":
        raise SystemExit("Use install-macos.sh --preview on Apple silicon.")
    root = Path(os.environ["LOCALAPPDATA"]) / "Programs"
    menu = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs"
    if args.restore:
        restore(root, menu)
    else:
        windows(root, menu, args.archive, args.use_for_herdr)
