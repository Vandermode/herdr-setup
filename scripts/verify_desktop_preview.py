"""Exercise archive checks and cutover without using installed programs or shortcuts."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import desktop_preview as preview


class PreviewTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name)
        self.package = self.folder / "test.zip"
        self.specs = {}
        lock = patch.dict(preview.LOCK, desktop_preview=self.specs)
        lock.start()
        self.addCleanup(lock.stop)

    def package_fixture(self, platform="windows-x86_64", revision=preview.REVISION):
        with zipfile.ZipFile(self.package, "w") as z:
            exe = "herdr-app.exe" if platform.startswith("windows") else "herdr-app"
            for name in (exe, "LICENSE", "THIRD-PARTY-NOTICES"):
                z.writestr(name, b"fixture")
            z.writestr("REVISION", revision + "\n")
            z.writestr("../unexpected", b"outside")
        self.specs[platform] = {"sha256": hashlib.sha256(self.package.read_bytes()).hexdigest()}

    def test_only_extract_known_files(self):
        for platform in ("windows-x86_64", "macos-aarch64"):
            with self.subTest(platform):
                self.package_fixture(platform)
                dest = self.folder / platform
                dest.mkdir()
                exe = preview.unpack_preview(platform, dest, self.package)
                self.assertEqual(exe.read_bytes(), b"fixture")
                self.assertEqual(len(list(dest.iterdir())), 4)
                self.assertFalse((self.folder / "unexpected").exists())

    def test_expired_build_accepts_only_a_verified_local_copy(self):
        platform = "macos-aarch64"
        self.package_fixture(platform)
        self.specs[platform]["expires_at"] = "2000-01-01T00:00:00Z"
        with self.assertRaisesRegex(SystemExit, "--preview-archive"):
            preview.unpack_preview(platform, self.folder)
        self.assertTrue(preview.unpack_preview(platform, self.folder, self.package).is_file())

    def test_corrupt_or_wrong_revision_never_reaches_destination(self):
        dest = self.folder / "out"
        dest.mkdir()
        self.package_fixture()
        with self.package.open("ab") as f:
            f.write(b"unexpected")
        with self.assertRaisesRegex(ValueError, "checksum"):
            preview.unpack_preview("windows-x86_64", dest, self.package)
        self.package_fixture(revision="0" * 40)
        with self.assertRaisesRegex(ValueError, "revision"):
            preview.unpack_preview("windows-x86_64", dest, self.package)
        self.assertEqual(list(dest.iterdir()), [])

    def desktop_fixture(self):
        self.package_fixture()
        root, menu = self.folder / "Programs", self.folder / "Start"
        menu.mkdir()
        app = root / "herdr-app"
        app.mkdir(parents=True)
        (app / "herdr-app.exe").write_bytes(b"original")
        (app / "herdr-app.svg").write_bytes(b"icon")
        self.specs["windows-x86_64"]["official_files"] = preview.inventory(app)
        if sys.platform == "win32":
            preview.update_links(root, menu, """
$link = $shell.CreateShortcut($app)
$link.TargetPath = $official
$link.Save()
""")
        return root, menu

    @unittest.skipUnless(sys.platform == "win32", "Requires Windows shortcuts")
    def test_migrate_shortcut_only_install_and_revert_standard_executable(self):
        root, menu = self.desktop_fixture()
        preview.windows(root, menu, self.package, True)
        stock = self.specs["windows-x86_64"]["official_files"]
        for _ in range(2):
            preview.windows(root, menu, self.package, False, install_default=True)
            self.assertEqual(preview.inventory(root / "Herdr Official"), stock)
            self.assertEqual((root / "herdr-app/herdr-app.exe").read_bytes(), b"fixture")
            preview.update_links(root, menu, """
if ($shell.CreateShortcut($app).TargetPath -ne $official) { throw "Not the standard EXE" }
if ($shell.CreateShortcut($backup).TargetPath -ne $savedExe) { throw "Missing original" }
if (!(Test-HerdrPreviewTarget ($shell.CreateShortcut($alternate)))) { throw "Missing preview" }
""")
        for _ in range(2):
            preview.restore(root, menu)
            self.assertEqual(preview.inventory(root / "herdr-app"), stock)
            self.assertEqual(preview.inventory(root / "Herdr Official"), stock)

    @unittest.skipUnless(sys.platform == "win32", "Requires Windows shortcuts")
    def test_short_profile_path_matches_long_shortcut_targets(self):
        import ctypes

        folder = self.folder / "Herdr profile with spaces"
        folder.mkdir()
        buf = ctypes.create_unicode_buffer(32768)
        length = ctypes.windll.kernel32.GetShortPathNameW(str(folder), buf, len(buf))
        self.assertTrue(0 < length < len(buf))
        if Path(buf.value).name == folder.name:
            self.skipTest("8.3 file names are disabled on this volume")
        self.folder = Path(buf.value)
        root, menu = self.desktop_fixture()
        preview.windows(root, menu, self.package, True)
        preview.windows(root, menu, self.package, False, install_default=True)
        self.assertEqual((folder / "Programs/herdr-app/herdr-app.exe").read_bytes(), b"fixture")
        preview.restore(root, menu)
        self.assertEqual((folder / "Programs/herdr-app/herdr-app.exe").read_bytes(), b"original")

    def test_swap_failure_preserves_current_directory_and_user_files(self):
        root, menu = self.desktop_fixture()
        dest = root / "Herdr Preview" / preview.REVISION[:12]
        dest.mkdir(parents=True)
        preview.unpack_preview("windows-x86_64", dest, self.package)
        stock = preview.inventory(root / "herdr-app")
        verified = preview.inventory(dest)
        with patch.object(preview, "update_links", side_effect=[None, OSError("Link is locked")]):
            with self.assertRaisesRegex(OSError, "locked"):
                preview.set_default(root, menu, verified)
        self.assertEqual(preview.inventory(root / "herdr-app"), stock)
        self.assertFalse((root / "Herdr Official").exists())
        (dest / "herdr-app.exe").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "after verification"):
            preview.set_default(root, menu, verified)
        (root / "herdr-app/notes").write_text("user")
        with self.assertRaisesRegex(ValueError, "Preserving"):
            preview.set_default(root, menu, verified)
        self.assertEqual((root / "herdr-app/notes").read_text(), "user")

    def test_unsupported_installs_and_pending_updates_are_left_untouched(self):
        root, menu = self.desktop_fixture()
        active = root / "herdr-app/herdr-app.exe"
        active.write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError, "Preserving"):
            preview.set_default(root, menu)
        (root / "herdr-app.new").mkdir()
        with self.assertRaisesRegex(ValueError, "pending"):
            preview.set_default(root, menu)
        self.assertEqual(active.read_bytes(), b"modified")
        with self.assertRaisesRegex(ValueError, "redirected"):
            preview.plain_child(root, "../outside")

    @unittest.skipUnless(sys.platform == "win32", "Requires Windows shortcuts")
    def test_install_repeat_restore_and_preserve_local_changes(self):
        self.package_fixture()
        root, menu = self.folder / "Programs", self.folder / "Start"
        menu.mkdir()
        original = root / "herdr-app/herdr-app.exe"
        original.parent.mkdir(parents=True)
        original.write_bytes(b"original")
        preview.update_links(root, menu, """
$link = $shell.CreateShortcut($app)
$link.TargetPath = $official
$link.Save()
""")
        saved = (menu / "Herdr.lnk").read_bytes()
        preview.windows(root, menu, self.package, False)
        self.assertEqual((menu / "Herdr.lnk").read_bytes(), saved)
        for _ in range(2):
            preview.windows(root, menu, self.package, True)
            self.assertEqual((menu / "Herdr Official.lnk").read_bytes(), saved)
            self.assertNotEqual((menu / "Herdr.lnk").read_bytes(), saved)
            preview.update_links(root, menu, """
if (!(Test-HerdrPreviewTarget ($shell.CreateShortcut($app)))) { throw "Unexpected launcher" }
""")
        for _ in range(2):
            preview.restore(root, menu)
            self.assertEqual((menu / "Herdr.lnk").read_bytes(), saved)
        dest = root / "Herdr Preview" / preview.REVISION[:12] / "herdr-app.exe"
        dest.write_bytes(b"custom")
        with self.assertRaisesRegex(ValueError, "Preserving local changes"):
            preview.windows(root, menu, self.package, True)
        self.assertEqual(dest.read_bytes(), b"custom")
        self.assertEqual(original.read_bytes(), b"original")
        self.assertEqual((menu / "Herdr.lnk").read_bytes(), saved)


if __name__ == "__main__":
    unittest.main()
