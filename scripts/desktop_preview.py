"""Verify native preview packages and manage the Windows desktop installation."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid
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
$savedExe = Join-Path $root 'Herdr Official\herdr-app.exe'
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
    # WScript.Shell reads back expanded targets even if TEMP or the profile
    # uses an 8.3 alias. Compare against the same spelling of the trusted paths.
    root = root.resolve(strict=True)
    menu = menu.resolve(strict=True)
    binary = Path(binary).resolve(strict=True) if binary else ""
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    subprocess.run([powershell, "-NoProfile", "-NonInteractive", "-Command", LINK_PATHS + script], check=True,
                   env=dict(os.environ, HERDR_PREVIEW_ROOT=str(root), HERDR_PREVIEW_MENU=str(menu),
                            HERDR_PREVIEW_EXE=str(binary), HERDR_PREVIEW_DEFAULT=str(int(use_for_herdr))),
                   creationflags=subprocess.CREATE_NO_WINDOW)


CHECK_DEFAULT_LINKS = r"""
if (!(Test-Path -LiteralPath $app -PathType Leaf)) { throw "Install Herdr first." }
$link = $shell.CreateShortcut($app)
if (($link.TargetPath -ne $official -and !(Test-HerdrPreviewTarget $link)) -or $link.Arguments) { throw "Preserving $app" }
if (Test-Path -LiteralPath $backup) {
    $saved = $shell.CreateShortcut($backup)
    if (($saved.TargetPath -notin @($official, $savedExe)) -or $saved.Arguments) { throw "Preserving $backup" }
}
"""
SET_DEFAULT_LINKS = r"""
foreach ($pair in @(@($app, $official), @($backup, $savedExe))) {
    $path, $exe = $pair
    if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Missing $exe" }
    $entry = $shell.CreateShortcut($path)
    $entry.TargetPath = $exe
    $entry.WorkingDirectory = $env:USERPROFILE
    $entry.Save()
    if ($shell.CreateShortcut($path).TargetPath -ne $exe) { throw "Cannot verify $path" }
}
"""


def plain_child(folder, name):
    """Both sides of every folder rename must be direct, unredirected children."""
    path = folder / name
    if (path.parent != folder or path.name != name or path.resolve() != folder.resolve() / name
            or path.is_symlink() or getattr(path, "is_junction", lambda: False)()):
        raise ValueError(f"Preserving redirected path {path}")
    return path


def inventory(folder):
    if not folder.is_dir():
        raise ValueError(f"Missing desktop folder {folder}")
    result = {}
    for item in folder.iterdir():
        info = item.lstat()
        if (not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                or item.name not in {"herdr-app.exe", "herdr-app.svg", "REVISION", "LICENSE", "THIRD-PARTY-NOTICES"}):
            raise ValueError(f"Preserving unrecognized item {item}")
        result[item.name] = hashlib.sha256(item.read_bytes()).hexdigest()
    return result


def set_default(root, menu, verified_files=None):
    """Switch the normal executable path, preserving the stock build and any running process."""
    active = plain_child(root, "herdr-app")
    saved = plain_child(root, "Herdr Official")
    store = plain_child(root, "Herdr Preview")
    stock = LOCK["desktop_preview"]["windows-x86_64"]["official_files"]
    if any((root / name).exists() for name in ("herdr-app.new", "herdr-app.new.json")):
        raise ValueError("An official desktop update is pending")
    if saved.exists() and inventory(saved) != stock:
        raise ValueError(f"Preserving a different backup at {saved}")
    current = inventory(active)
    if current != stock:
        # Upgrade or restore only an exact copy of a version we kept alongside it.
        marker = active / "REVISION"
        rev = marker.read_text(encoding="ascii").strip() if "REVISION" in current else ""
        if (not saved.exists() or len(rev) != 40 or any(c not in "0123456789abcdef" for c in rev)
                or current != inventory(plain_child(store, rev[:12]))):
            raise ValueError(f"Preserving unrecognized desktop at {active}")
    source = saved if verified_files is None else plain_child(store, REVISION[:12])
    desired = stock if verified_files is None else verified_files
    if inventory(source) != desired:
        raise ValueError("The desktop files changed after verification")
    update_links(root, menu, CHECK_DEFAULT_LINKS)
    if current == desired:
        update_links(root, menu, SET_DEFAULT_LINKS)
        return
    # Like Herdr's updater, swap sibling directories. Windows keeps the
    # previous process mapped to its files until it exits. Do not delete them.
    stage = plain_child(root, "herdr-stage-" + uuid.uuid4().hex)
    previous = plain_child(store, "previous-" + uuid.uuid4().hex) if saved.exists() else saved
    links = [menu / name for name in ("Herdr.lnk", "Herdr Official.lnk")]
    before = {link: link.read_bytes() for link in links if link.is_file()}
    stage.mkdir()
    for name in desired:
        shutil.copyfile(source / name, stage / name, follow_symlinks=False)
    if inventory(stage) != desired or inventory(active) != current or previous.exists():
        raise ValueError("Installation changed during staging")
    active.rename(previous)
    try:
        stage.rename(active)
        if inventory(active) != desired or inventory(saved) != stock:
            raise ValueError("Unexpected desktop contents after switching")
        update_links(root, menu, SET_DEFAULT_LINKS)
    except BaseException:
        if not stage.exists():
            active.rename(stage)
        previous.rename(active)
        for link, data in before.items():
            link.write_bytes(data)
        raise
    print("Default desktop", active, "previous files retained at", previous)


def windows(root, menu, archive, use_for_herdr, install_default=False):
    parent = plain_child(root, "Herdr Preview")
    parent.mkdir(parents=True, exist_ok=True)
    dest = plain_child(parent, REVISION[:12])
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        stage = Path(tmp) / "verified"
        stage.mkdir()
        binary = unpack_preview("windows-x86_64", stage, archive)
        if archive is None:
            (stage / "preview.zip").unlink()
        verified_files = inventory(stage)
        if dest.exists():
            if inventory(dest) != verified_files:
                raise ValueError(f"Preserving local changes at {dest}")
        else:
            stage.rename(dest)
    if use_for_herdr and (root / "Herdr Official").exists():
        raise ValueError("This desktop uses the standard path. Use --install-default to update it.")
    update_links(root, menu, SHORTCUTS, dest / binary.name, use_for_herdr)
    if install_default:
        set_default(root, menu, verified_files)
    print("Installed Herdr Preview", REVISION, "at", dest)


def restore(root, menu):
    if (root / "Herdr Official").exists():
        set_default(root, menu)
        print("Restored the original Herdr desktop")
        return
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
    action.add_argument("--install-default", action="store_true",
                        help="Install at the usual executable path and preserve Herdr Official")
    action.add_argument("--restore", action="store_true", help="Restore the original Herdr desktop or launcher")
    parser.add_argument("--archive", type=Path, help="Local copy of the pinned Windows artifact ZIP")
    args = parser.parse_args()
    if sys.platform != "win32":
        raise SystemExit("Use install-macos.sh --preview on Apple silicon.")
    root = Path(os.environ["LOCALAPPDATA"]) / "Programs"
    menu = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs"
    if args.restore:
        restore(root, menu)
    else:
        windows(root, menu, args.archive, args.use_for_herdr, args.install_default)
