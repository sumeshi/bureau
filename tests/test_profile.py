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

from scripts import tools, wallpaper, xfwm

PROFILE = tools.ROOT / "archiso"
ROOT = PROFILE / "airootfs"


class Assets(unittest.TestCase):
    def test_locked_commands(self):
        commands = set()
        for tool in tomllib.loads(tools.LOCK.read_text()).values():
            for spec in [tool, *tool.get("files", {}).values(), *tool.get("sources", {}).values()]:
                self.assertRegex(spec["sha256"], r"^[a-f0-9]{64}$")
                self.assertTrue(spec["url"].startswith("https://"))
                self.assertNotIn("/latest/", spec["url"])
            self.assertTrue(commands.isdisjoint(tool["commands"]))
            commands.update(tool["commands"])
        self.assertEqual(commands, {
            "evtx2es", "evtx2json", "mft2es", "mft2json", "prefetch2es", "prefetch2json",
            "imhex", "magika", "yr",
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
        self.assertEqual(config["Seat:*"]["autologin-session"], "xfce")
        self.assertIn(f"m {user} autologin", (ROOT / "etc/sysusers.d/bureau.conf").read_text())
        self.assertEqual(user, "operator")
        self.assertIn(f"/home/{user} /usr/bin/fish", (ROOT / "etc/sysusers.d/bureau.conf").read_text())
        self.assertIn(f"/home/{user} 0750 {user} {user}", (ROOT / "etc/tmpfiles.d/bureau.conf").read_text())
        self.assertEqual((ROOT / "etc/systemd/system/display-manager.service").readlink().name, "lightdm.service")
        self.assertIn(
            f"C /home/{user}/.config/xfce4 0700 {user} {user} - /etc/bureau/xfce4",
            (ROOT / "etc/tmpfiles.d/bureau.conf").read_text().splitlines(),
        )
        packages = set((PROFILE / "packages.x86_64").read_text().splitlines())
        required = {
            "lightdm", "lightdm-gtk-greeter", "xorg-server", "xfwm4", "xfce4-session",
            "xfce4-panel", "xfce4-terminal", "xfdesktop", "xfce4-settings", "xorg-xrandr",
            "thunar", "rofi", "dunst", "fish", "tmux", "neovim", "fd", "eza", "ripgrep",
            "fzf", "bat", "zoxide", "lazygit", "superfile", "ttf-hack-nerd", "chromium",
            "wireshark-cli", "wireshark-qt", "libewf", "fuse2", "sleuthkit", "volatility3",
            "duckdb", "sqlitebrowser", "perl-image-exiftool", "docker", "docker-compose",
        }
        self.assertFalse(required - packages)
        self.assertFalse({"plasma-desktop", "kwin", "i3-wm", "polybar", "alacritty", "yara"} & packages)

    def channel(self, name):
        directory = ROOT / "etc/bureau/xfce4/xfconf/xfce-perchannel-xml"
        root = ET.parse(directory / f"{name}.xml").getroot()
        self.assertEqual(root.get("name"), name)
        return root

    def test_top_panel(self):
        channel = self.channel("xfce4-panel")
        panels = channel.find("property[@name='panels']")
        self.assertEqual([p.get("value") for p in panels.findall("value")], ["1"])
        bar = panels.find("property[@name='panel-1']")
        self.assertIn("p=6;", bar.find("property[@name='position']").get("value"))
        ids = bar.findall("property[@name='plugin-ids']/value")
        plugins = [channel.find(f".//property[@name='plugin-{i.get('value')}']") for i in ids]
        self.assertIn("tasklist", [p.get("value") for p in plugins])
        launchers = [p.find("property[@name='items']/value").get("value")
                     for p in plugins if p.get("value") == "launcher"]
        self.assertEqual([Path(item).name for item in launchers], [
            "bureau-apps.desktop", "thunar.desktop", "xfce4-terminal.desktop",
            "trivium.desktop", "codium.desktop", "chromium.desktop",
            "bureau-help.desktop", "bureau-power.desktop",
        ])
        for name in launchers:
            if name in ("/usr/share/applications/chromium.desktop", "/usr/share/applications/thunar.desktop"):
                continue
            entry = configparser.ConfigParser(interpolation=None)
            entry.read(ROOT / name.lstrip("/"))
            icon = entry["Desktop Entry"]["Icon"]
            self.assertTrue((ROOT / f"usr/share/icons/Bureau/scalable/apps/{icon}.svg").is_file())

    def test_native_window_controls(self):
        general = self.channel("xfwm4").find("property[@name='general']")
        self.assertEqual(general.find("property[@name='theme']").get("value"), "Bureau")
        self.assertTrue(general.find("property[@name='button_layout']").get("value").endswith("|HMC"))
        with tempfile.TemporaryDirectory() as tmp:
            xfwm.generate(Path(tmp))
            for button in ("hide", "maximize", "maximize-toggled", "close"):
                for state in ("active", "inactive", "prelight", "pressed"):
                    xpm = (Path(tmp) / f"{button}-{state}.xpm").read_text()
                    self.assertIn(f'"{xfwm.WIDTH} {xfwm.HEIGHT} ', xpm)

    def test_shortcuts(self):
        channel = self.channel("xfce4-keyboard-shortcuts")
        def bindings(group):
            node = channel.find(f"property[@name='{group}']/property[@name='custom']")
            values = {p.get("name"): p.get("value") for p in node}
            self.assertEqual(values.pop("override"), "true")
            self.assertEqual(len(values), len(node) - 1)
            return values

        apps, wm = bindings("commands"), bindings("xfwm4")
        self.assertTrue(apps.keys().isdisjoint(wm))
        self.assertEqual(apps["F12"], apps["<Super>grave"])
        self.assertIn("--drop-down", apps["F12"])
        self.assertIn("tmux new-session -A -s scratch", apps["F12"])
        self.assertIn("tmux new-session", apps["<Super>Return"])
        self.assertIn("shortcuts.sh", apps["<Super>slash"])
        self.assertIn("-show drun", apps["<Super>d"])
        self.assertEqual(apps["<Super>b"], "chromium")
        self.assertEqual(wm["<Alt>F4"], "close_window_key")
        self.assertEqual(wm["<Super>Left"], "tile_left_key")
        guide = (ROOT / "usr/local/share/bureau/shortcuts.sh").read_text()
        for key in ("F12", "Alt + F4", "Super + B", "Escape,Super+slash"):
            self.assertIn(key, guide)

    def test_terminal_profile(self):
        terminal = self.channel("xfce4-terminal")
        self.assertIn("Hack Nerd Font Mono", terminal.find("property[@name='font-name']").get("value"))
        self.assertEqual(terminal.find("property[@name='dropdown-keep-above']").get("value"), "true")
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
        for name in ("bureau-menu", "org.xfce.thunar", "trivium", "codium", "org.xfce.terminal", "nvim",
                     "chromium", "org.wireshark.Wireshark", "sqlitebrowser", "imhex", "bureau-help", "bureau-power"):
            svg = ET.parse(icons / f"{name}.svg").getroot()
            self.assertEqual(svg.get("viewBox"), "0 0 32 32")
            self.assertEqual(svg.get("fill"), "#d9dfe7")
        self.assertTrue((icons / "utilities-terminal.svg").samefile(icons / "org.xfce.terminal.svg"))
        notices = shared / "licenses/bureau-icons"
        self.assertIn("@carbon/icons", (notices / "NOTICE").read_text())
        self.assertIn("Apache License", (notices / "LICENSE").read_text())
        png = (tools.ROOT / "branding/wallpaper.png").read_bytes()
        self.assertEqual(struct.unpack(">II", png[16:24]), (3840, 2160))
        background, logo = ET.fromstring(wallpaper.wallpaper(1920, 1080, 16))
        self.assertEqual(background.get("fill"), "#0c111b")
        self.assertAlmostEqual(float(logo.get("x")) * 2 + float(logo.get("width")), 1920)
