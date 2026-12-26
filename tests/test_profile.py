import configparser
import hashlib
from json import loads
import os
from pathlib import Path
import struct
import subprocess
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
        config.read(ROOT / "etc/lightdm/lightdm.conf.d/10-bureau.conf")
        user = config["Seat:*"]["autologin-user"]
        self.assertEqual(config["Seat:*"]["autologin-session"], "i3")
        self.assertIn(f"m {user} autologin", (ROOT / "etc/sysusers.d/bureau.conf").read_text())
        self.assertEqual(user, "operator")
        self.assertIn(f"/home/{user} /usr/bin/fish", (ROOT / "etc/sysusers.d/bureau.conf").read_text())
        self.assertIn(f"/home/{user} 0750 {user} {user}", (ROOT / "etc/tmpfiles.d/bureau.conf").read_text())
        self.assertEqual((ROOT / "etc/systemd/system/display-manager.service").readlink().name, "lightdm.service")
        self.assertIn(
            f"C /home/{user}/.config/i3/config 0600 {user} {user} - /etc/bureau/i3.conf",
            (ROOT / "etc/tmpfiles.d/bureau.conf").read_text().splitlines(),
        )
        packages = set((PROFILE / "packages.x86_64").read_text().splitlines())
        required = {
            "lightdm", "lightdm-gtk-greeter", "xorg-server", "xorg-xprop", "i3-wm", "polybar", "alacritty",
            "thunar", "feh", "rofi", "dunst", "fish", "tmux", "neovim", "fd", "eza", "ripgrep",
            "fzf", "bat", "zoxide", "lazygit", "superfile", "ttf-hack-nerd",
        }
        self.assertFalse(required - packages)
        self.assertFalse({"plasma-desktop", "plasma-workspace", "kwin", "yakuake"} & packages)

    def test_panel_and_keys(self):
        panel = configparser.ConfigParser(interpolation=None)
        panel.read(ROOT / "etc/bureau/polybar.ini")
        bar = panel["bar/bureau"]
        self.assertFalse(bar.getboolean("bottom"))
        for part in ("modules-left", "modules-center", "modules-right"):
            for name in bar[part].split():
                self.assertIn("module/" + name, panel)
        config = (ROOT / "etc/bureau/i3.conf").read_text()
        self.assertIn("polybar --config=/etc/bureau/polybar.ini bureau", config)
        self.assertIn("bindsym F12 exec --no-startup-id bash $tools/dropdown.sh", config)
        self.assertIn("bindsym $mod+grave exec --no-startup-id bash $tools/dropdown.sh", config)
        self.assertIn("bindsym $mod+Shift+space floating toggle", config)
        self.assertIn("bindsym $mod+d exec --no-startup-id $rofi -show drun", config)

    def test_shortcuts_and_close_button(self):
        panel = configparser.ConfigParser(interpolation=None)
        panel.read(ROOT / "etc/bureau/polybar.ini")
        bar = panel["bar/bureau"]
        self.assertIn("title close", bar["modules-center"])
        self.assertIn("help", bar["modules-left"].split())
        self.assertEqual(panel["module/close"]["tail"], "true")
        self.assertTrue(panel["module/close"]["exec"].endswith("/close.sh"))
        self.assertTrue(panel["module/help"]["click-left"].endswith("/shortcuts.sh"))
        config = (ROOT / "etc/bureau/i3.conf").read_text()
        self.assertIn("bindsym $mod+slash exec --no-startup-id bash $tools/shortcuts.sh", config)
        guide = (ROOT / "usr/local/share/bureau/shortcuts.sh").read_text()
        self.assertIn("Escape,Super+slash", guide)
        for key in ("F12", "Super + Shift + Q", "Super + Shift + Space"):
            self.assertIn(key, guide)

    def test_close_targets_only_the_displayed_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            xprop = Path(tmp) / "xprop"
            xprop.write_text("""#!/bin/sh
case "$1" in
    -root) for id in 0x0 0x2a 0x2b 0x2c; do echo "window id # $id"; done ;;
    -id) case "$2" in
        0x2a) echo 'WM_CLASS(STRING) = "thunar", "Thunar"' ;;
        0x2b) echo 'WM_CLASS(STRING) = "codium", "VSCodium"' ;;
        *) exit 1 ;;
    esac ;;
esac
""")
            xprop.chmod(0o755)
            result = subprocess.run(
                ["bash", ROOT / "usr/local/share/bureau/close.sh"],
                env=dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"]),
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(result.stdout.splitlines(), ["", "%{A1:i3-msg '[id=42] kill':}  ×  %{A}", "", ""])

    def test_terminal_profile(self):
        profile = tomllib.loads((ROOT / "etc/alacritty/alacritty.toml").read_text())
        self.assertEqual(profile["font"]["normal"]["family"], "Hack Nerd Font Mono")
        self.assertEqual(profile["terminal"]["shell"]["program"], "/usr/bin/tmux")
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
        self.assertEqual(settings["window.menuBarVisibility"], "visible")
        self.assertEqual(settings["workbench.activityBar.location"], "default")
        self.assertTrue(settings.get("window.commandCenter", True))
        self.assertFalse(settings["workbench.layoutControl.enabled"])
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
        config.read(ROOT / "etc/gtk-3.0/settings.ini")
        icons = shared / "icons" / config["Settings"]["gtk-icon-theme-name"] / "scalable/apps"
        for name in ["bureau-menu", "org.xfce.thunar", "trivium", "codium", "Alacritty", "nvim"]:
            svg = ET.parse(icons / f"{name}.svg").getroot()
            self.assertEqual(svg.get("viewBox"), "0 0 32 32")
            self.assertEqual(svg.get("fill"), "#d9dfe7")
        self.assertTrue((icons / "utilities-terminal.svg").samefile(icons / "Alacritty.svg"))
        notices = shared / "licenses/bureau-icons"
        self.assertIn("@carbon/icons", (notices / "NOTICE").read_text())
        self.assertIn("Apache License", (notices / "LICENSE").read_text())
        png = (tools.ROOT / "branding/wallpaper.png").read_bytes()
        self.assertEqual(struct.unpack(">II", png[16:24]), (3840, 2160))
        background, logo = ET.fromstring(wallpaper.wallpaper(1920, 1080, 16))
        self.assertEqual(background.get("fill"), "#0c111b")
        self.assertAlmostEqual(float(logo.get("x")) * 2 + float(logo.get("width")), 1920)
