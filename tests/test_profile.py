import configparser
import hashlib
from json import loads
from pathlib import Path
import struct
import tempfile
import tomllib
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile

from scripts import tools, wallpaper

PROFILE = tools.ROOT / "archiso"
ROOT = PROFILE / "airootfs"


class Assets(unittest.TestCase):
    def test_locked_commands(self):
        commands = set()
        for tool in tomllib.loads(tools.LOCK.read_text()).values():
            for spec in [tool, *tool.get("files", {}).values()]:
                self.assertRegex(spec["sha256"], r"^[a-f0-9]{64}$")
                self.assertTrue(spec["url"].startswith("https://"))
                self.assertNotIn("/latest/", spec["url"])
            self.assertTrue(commands.isdisjoint(tool["commands"]))
            commands.update(tool["commands"])
        self.assertEqual(commands, {
            "evtx2es", "evtx2json", "mft2es", "mft2json", "prefetch2es", "prefetch2json",
            "reg2es", "reg2json", "ntfsfind", "ntfsdump", "qlt", "trivium", "codium",
        })

    def test_install_keeps_notices_and_rejects_changed_cache(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tools, "CACHE", Path(tmp)):
            path = Path(tmp) / "test.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("parser", "test")
                z.writestr("third-party/LICENSE", "notice")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            cached = path.rename(Path(tmp) / digest)
            spec = dict(url="https://example.org/parser.zip", sha256=digest, commands={"parse": "parser"})
            root = Path(tmp) / "root"
            tools.install("example", spec, root)
            command = root / "usr/local/bin/parse"
            self.assertEqual(command.read_text(), "test")
            self.assertTrue(command.stat().st_mode & 0o111)
            self.assertEqual((command.resolve().parent / "third-party/LICENSE").read_text(), "notice")
            cached.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                tools.install("example", spec, Path(tmp) / "new")

    def test_zip_cannot_write_outside_tool(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tools, "CACHE", Path(tmp)):
            path = Path(tmp) / "test.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("../escape", "invalid")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            path.rename(Path(tmp) / digest)
            with self.assertRaisesRegex(ValueError, "Unsafe zip entry"):
                tools.install("example", dict(url="https://example.org/a.zip", sha256=digest), Path(tmp))


class Desktop(unittest.TestCase):
    def test_live_user_and_session(self):
        config = configparser.ConfigParser()
        config.read(ROOT / "etc/sddm.conf.d/10-bureau.conf")
        user = config["Autologin"]["User"]
        self.assertEqual(user, "operator")
        self.assertIn(f"/home/{user} /usr/bin/fish", (ROOT / "etc/sysusers.d/bureau.conf").read_text())
        self.assertIn(f"/home/{user} 0750 {user} {user}", (ROOT / "etc/tmpfiles.d/bureau.conf").read_text())
        self.assertEqual((ROOT / "etc/systemd/system/display-manager.service").readlink().name, "sddm.service")
        self.assertIn("Exec=yakuake", (ROOT / "etc/xdg/autostart/org.kde.yakuake.desktop").read_text())
        packages = set((PROFILE / "packages.x86_64").read_text().splitlines())
        required = {
            "kwin", "yakuake", "fish", "tmux", "neovim", "fd", "eza", "ripgrep",
            "fzf", "bat", "zoxide", "lazygit", "superfile", "ttf-hack-nerd",
        }
        self.assertFalse(required - packages)

    def test_terminal_profile(self):
        profile = configparser.ConfigParser()
        profile.read(ROOT / "usr/share/konsole/Bureau.profile")
        self.assertEqual(profile["Appearance"]["Font"].split(",")[0], "Hack Nerd Font Mono")
        picker = "/usr/local/share/bureau/pick.fish"
        self.assertTrue((ROOT / picker.lstrip("/")).is_file())
        tmux = (ROOT / "etc/tmux.conf").read_text()
        for mode in ("session", "window", "pane"):
            self.assertIn(f"fish {picker} {mode}", tmux)

    def test_vscodium_defaults(self):
        source = "usr/local/share/bureau/vscodium/settings.json"
        settings = loads((ROOT / source).read_text())
        self.assertIn(
            f"C /home/operator/.config/VSCodium/User/settings.json 0600 operator operator - /{source}",
            (ROOT / "etc/tmpfiles.d/bureau.conf").read_text().splitlines(),
        )
        self.assertEqual(settings["window.menuBarVisibility"], "toggle")
        self.assertEqual(settings["workbench.activityBar.location"], "hidden")
        self.assertFalse(settings["editor.minimap.enabled"])
        self.assertTrue(settings["chat.disableAIFeatures"])
        self.assertIn("Hack Nerd Font Mono", settings["editor.fontFamily"])

        extension = tools.ROOT / "branding/theme-bureau"
        manifest = loads((extension / "package.json").read_text())
        theme, = manifest["contributes"]["themes"]
        self.assertEqual(theme["label"], settings["workbench.colorTheme"])
        colors = loads((extension / theme["path"]).read_text())["colors"]
        self.assertEqual(colors["editor.background"].lower(), "#0c111b")
        self.assertEqual(colors["tab.activeForeground"].lower(), "#f4b765")

    def test_english_session_in_utc(self):
        self.assertEqual((ROOT / "etc/locale.conf").read_text().strip(), "LANG=C.UTF-8")
        self.assertEqual((ROOT / "etc/localtime").readlink(), Path("/usr/share/zoneinfo/UTC"))

    def test_wallpaper_and_theme(self):
        shared = ROOT / "usr/share"
        config = configparser.ConfigParser()
        config.read(ROOT / "etc/xdg/kdeglobals")
        theme = shared / "plasma/look-and-feel" / config["KDE"]["LookAndFeelPackage"]
        self.assertEqual(loads((theme / "metadata.json").read_text())["KPlugin"]["Id"], theme.name)
        config.read(theme / "contents/defaults")
        self.assertTrue((shared / "wallpapers" / config["Wallpaper"]["Image"] / "metadata.json").is_file())
        icons = shared / "icons" / config["Icons"]["Theme"] / "scalable/apps"
        for name in ["bureau-menu", "org.kde.dolphin", "trivium", "codium", "yakuake", "nvim"]:
            svg = ET.parse(icons / f"{name}.svg").getroot()
            self.assertEqual(svg.get("viewBox"), "0 0 32 32")
            self.assertEqual(svg.get("fill"), "#d9dfe7")
        self.assertTrue((icons / "utilities-terminal.svg").samefile(icons / "yakuake.svg"))
        notices = shared / "licenses/bureau-icons"
        self.assertIn("@carbon/icons", (notices / "NOTICE").read_text())
        self.assertIn("Apache License", (notices / "LICENSE").read_text())
        png = (tools.ROOT / "branding/wallpaper.png").read_bytes()
        self.assertEqual(struct.unpack(">II", png[16:24]), (3840, 2160))
        background, logo = ET.fromstring(wallpaper.wallpaper(1920, 1080, 16))
        self.assertEqual(background.get("fill"), "#0c111b")
        self.assertAlmostEqual(float(logo.get("x")) * 2 + float(logo.get("width")), 1920)
