import configparser
import hashlib
import io
from json import loads
from pathlib import Path
import struct
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import xml.etree.ElementTree as ET
import zipfile

from scripts.profile import tools, wallpaper, xfwm

PROFILE = tools.ROOT / "archiso"
ROOT = PROFILE / "airootfs"


class Assets(unittest.TestCase):
    def test_503_retries_and_only_caches_verified_bytes(self):
        url = "https://example.org/LICENSE"
        spec = dict(url=url, sha256=hashlib.sha256(b"license").hexdigest())
        busy = HTTPError(url, 503, "busy", {"Retry-After": "5"}, None)
        with tempfile.TemporaryDirectory() as tmp, patch.object(tools, "CACHE", Path(tmp)), \
                patch.object(tools.time, "sleep") as sleep, \
                patch.object(tools, "urlopen", side_effect=[busy, io.BytesIO(b"license")]) as fetch:
            path = tools.asset(spec, download=True)
            self.assertEqual(path.read_bytes(), b"license")
            self.assertEqual(fetch.call_count, 2)
            sleep.assert_called_once_with(5)

    def test_download_retries_are_bounded_and_never_accept_a_digest_mismatch(self):
        url = "https://example.org/LICENSE"
        spec = dict(url=url, sha256="0" * 64)
        for response, error, attempts in [
            (io.BytesIO(b"wrong"), ValueError, 1),
            (HTTPError(url, 404, "missing", {}, None), HTTPError, 1),
            (TimeoutError(), TimeoutError, 4),
        ]:
            with self.subTest(error=error), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(tools, "CACHE", Path(tmp)), patch.object(tools.time, "sleep"), \
                    patch.object(tools, "urlopen", side_effect=[response] * attempts) as fetch:
                with self.assertRaises(error):
                    tools.asset(spec, download=True)
                self.assertEqual(fetch.call_count, attempts)
                self.assertEqual(list(Path(tmp).iterdir()), [])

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
            "reg2es", "reg2json", "ntfsfind", "ntfsdump", "qlt", "langscan", "trivium", "codium",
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
            "open-vm-tools", "gtkmm3", "libxtst", "fuse3", "fastfetch",
            "lightdm", "lightdm-gtk-greeter", "xorg-server", "xfwm4", "xfce4-session",
            "xfce4-panel", "xfce4-terminal", "xfdesktop", "xfce4-settings", "xorg-xrandr",
            "thunar", "rofi", "dunst", "fish", "tmux", "neovim", "fd", "eza", "ripgrep",
            "fzf", "bat", "zoxide", "lazygit", "superfile", "ttf-hack-nerd", "chromium",
            "wireshark-cli", "wireshark-qt", "libewf", "fuse2", "sleuthkit", "volatility3", "dotnet-runtime-10.0",
            "duckdb", "sqlitebrowser", "perl-image-exiftool", "docker", "docker-compose",
            "fmt", "glfw", "mbedtls3", "md4c", "yara",
        }
        self.assertFalse(required - packages)
        self.assertFalse(any(name.startswith("dotnet-sdk") for name in packages))
        self.assertFalse({"plasma-desktop", "kwin", "i3-wm", "polybar", "alacritty"} & packages)
        self.assertIn("NoExtract = usr/bin/yara usr/bin/yarac", (PROFILE / "pacman.conf").read_text().splitlines())

    def channel(self, name):
        directory = ROOT / "etc/bureau/xfce4/xfconf/xfce-perchannel-xml"
        root = ET.parse(directory / f"{name}.xml").getroot()
        self.assertEqual(root.get("name"), name)
        return root

    def test_panels(self):
        channel = self.channel("xfce4-panel")
        panels = channel.find("property[@name='panels']")
        self.assertEqual([p.get("value") for p in panels.findall("value")], ["1", "2"])
        plugins = {p.get("name"): p for p in channel.find("property[@name='plugins']")}

        def panel(number, position, size, icon_size):
            bar = panels.find(f"property[@name='panel-{number}']")
            props = {p.get("name"): p.get("value") for p in bar}
            self.assertTrue(props["position"].startswith(f"p={position};"))
            self.assertEqual(props["size"], str(size))
            self.assertEqual(props["icon-size"], str(icon_size))
            ids = bar.findall("property[@name='plugin-ids']/value")
            return [plugins[f"plugin-{i.get('value')}"] for i in ids]

        def launchers(items):
            return [p.find("property[@name='items']/value").get("value")
                    for p in items if p.get("value") == "launcher"]

        top = panel(1, 6, 28, 16)
        bottom = panel(2, 10, 32, 18)
        self.assertTrue(set(top).isdisjoint(bottom))
        autohide = panels.find("property[@name='panel-2']/property[@name='autohide-behavior']")
        self.assertEqual(autohide.get("value"), "1")
        required = {"applicationsmenu", "tasklist", "pager", "systray", "clock"}
        self.assertFalse(required - {p.get("value") for p in top})
        self.assertEqual(launchers(top), [
            "/usr/local/share/applications/bureau-help.desktop",
            "/usr/local/share/applications/bureau-power.desktop",
        ])
        self.assertEqual(launchers(bottom), [
            "/usr/share/applications/thunar.desktop",
            "/usr/local/share/applications/xfce4-terminal.desktop",
            "/usr/local/share/applications/trivium.desktop",
            "/usr/local/share/applications/codium.desktop",
            "/usr/share/applications/chromium.desktop",
        ])
        menu = next(p for p in top if p.get("value") == "applicationsmenu")
        self.assertEqual(menu.find("property[@name='button-icon']").get("value"), "bureau-menu")

    def test_applications_menu(self):
        # Leave application discovery to the packaged Xfce menu and the XDG data dirs.
        plugins = self.channel("xfce4-panel").find("property[@name='plugins']")
        menu = plugins.find("property[@value='applicationsmenu']")
        self.assertIsNone(menu.find("property[@name='custom-menu-file']"))
        self.assertIsNone(menu.find("property[@name='use-custom-menu']"))
        self.assertFalse(list(ROOT.rglob("xfce-applications.menu")))
        self.assertNotIn("xfce-applications.menu", (ROOT / "etc/tmpfiles.d/bureau.conf").read_text())
        exclusions = {value for line in (PROFILE / "pacman.conf").read_text().splitlines()
                      if line.startswith("NoExtract =") for value in line.split()[2:]
                      if value.startswith("usr/share/applications/")}
        self.assertEqual(exclusions, {f"usr/share/applications/{name}.desktop" for name in
                                      ("xfce4-mail-reader", "qv4l2", "qvidcap")})
        rofi = (ROOT / "etc/bureau/rofi.rasi").read_text()
        self.assertNotIn("drun-categories", rofi)
        self.assertNotIn("drun-exclude-categories", rofi)
        helpers = (ROOT / "etc/bureau/xfce4/helpers.rc").read_text()
        self.assertIn("WebBrowser=chromium", helpers.splitlines())

        local = ROOT / "usr/local/share/applications"
        for name in ("trivium", "codium", "imhex", "xfce4-terminal", "bureau-help"):
            self.assertTrue((local / f"{name}.desktop").is_file())
        for path in local.glob("*.desktop"):
            entry = configparser.ConfigParser(interpolation=None)
            entry.read(path)
            app = entry["Desktop Entry"]
            if path.name != "bureau-power.desktop":
                self.assertFalse(app.getboolean("NoDisplay", False), path)
                self.assertFalse(app.getboolean("Hidden", False), path)
                self.assertTrue(app["Categories"], path)
            icon = ROOT / f"usr/share/icons/Bureau/scalable/apps/{app['Icon']}.svg"
            self.assertTrue(icon.is_file(), icon)

    def test_native_window_controls(self):
        general = self.channel("xfwm4").find("property[@name='general']")
        self.assertEqual(general.find("property[@name='theme']").get("value"), "Bureau")
        self.assertTrue(general.find("property[@name='button_layout']").get("value").endswith("|HMC"))
        self.assertEqual(general.find("property[@name='mousewheel_rollup']").get("value"), "false")

        workspaces = general.find("property[@name='workspace_names']")
        self.assertEqual([w.get("value") for w in workspaces], ["1", "2", "3", "4"])
        with tempfile.TemporaryDirectory() as tmp:
            xfwm.generate(Path(tmp))
            for button in ("hide", "maximize", "maximize-toggled", "close"):
                for state in ("active", "inactive", "prelight", "pressed"):
                    xpm = (Path(tmp) / f"{button}-{state}.xpm").read_text()
                    self.assertIn('"26 22 ', xpm)

    def test_thunar_details(self):
        view = {p.get("name"): p.get("value") for p in self.channel("thunar")}
        self.assertEqual(view["last-view"], "ThunarDetailsView")
        self.assertEqual(view["last-details-view-zoom-level"], "THUNAR_ZOOM_LEVEL_25_PERCENT")
        self.assertEqual(view["misc-small-toolbar-icons"], "true")
        self.assertEqual(view["shortcuts-icon-size"], "THUNAR_ICON_SIZE_16")
        self.assertEqual(view["misc-symbolic-icons-in-sidepane"], "true")

    def test_rofi_mouse_bindings(self):
        rofi = (ROOT / "etc/bureau/rofi.rasi").read_text()
        self.assertRegex(rofi, r'(?m)^\s*me-select-entry:\s*"";')
        self.assertRegex(rofi, r'(?m)^\s*me-accept-entry:\s*"MousePrimary";')

    def test_vmware_integration(self):
        system = ROOT / "etc/systemd/system"
        for unit in ("vmtoolsd.service", "vmware-vmblock-fuse.service"):
            link = system / "multi-user.target.wants" / unit
            self.assertEqual(link.readlink(), Path("/usr/lib/systemd/system") / unit)
        order = (system / "vmware-vmblock-fuse.service.d/desktop.conf").read_text()
        self.assertIn("Before=display-manager.service", order)

    def test_desktop_file_actions(self):
        desktop = self.channel("xfce4-desktop")
        icons = desktop.find("property[@name='desktop-icons']")
        self.assertEqual(icons.find("property[@name='style']").get("value"), "2")
        self.assertEqual(icons.find("property[@name='icon-size']").get("value"), "24")
        for item in ("home", "trash", "filesystem", "removable"):
            icon = icons.find(f"property[@name='file-icons']/property[@name='show-{item}']")
            self.assertEqual(icon.get("value"), "false")
        self.assertEqual(desktop.find("property[@name='desktop-menu']/property[@name='show']").get("value"), "true")
        self.assertIn("d /home/operator/Desktop 0700 operator operator -",
                      (ROOT / "etc/tmpfiles.d/bureau.conf").read_text().splitlines())

    def test_release_identity(self):
        release = (ROOT / "etc/os-release").read_text().splitlines()
        for field in ('NAME="SIPDEP Bureau"', 'PRETTY_NAME="SIPDEP Bureau"', "ID=sipdep-bureau",
                      "ID_LIKE=arch", "LOGO=sipdep-bureau-logo"):
            self.assertIn(field, release)
        self.assertIn("NoExtract = etc/lsb-release", (PROFILE / "pacman.conf").read_text().splitlines())
        self.assertIn("C /etc/lsb-release 0644 root root - /etc/bureau/lsb-release",
                      (ROOT / "etc/tmpfiles.d/bureau.conf").read_text().splitlines())
        config = loads((ROOT / "etc/xdg/fastfetch/config.jsonc").read_text())
        self.assertEqual(config["logo"]["type"], "file")
        self.assertEqual(config["logo"]["source"], "/etc/xdg/fastfetch/bureau.txt")
        self.assertIn({"type": "custom", "key": "Base", "format": "Arch Linux"}, config["modules"])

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
        self.assertEqual(apps["<Alt>F1"], "xfce4-popup-applicationsmenu")
        self.assertNotIn("F12", apps)
        self.assertEqual(apps["<Primary>i"], apps["<Super>grave"])
        self.assertEqual(apps["<Shift><Super>e"], "xfce4-session-logout")
        power = configparser.ConfigParser()
        power.read(ROOT / "usr/local/share/applications/bureau-power.desktop")
        self.assertEqual(power["Desktop Entry"]["Exec"], "xfce4-session-logout")
        self.assertIn("--drop-down", apps["<Primary>i"])
        self.assertIn("tmux new-session -A -s scratch", apps["<Primary>i"])
        self.assertIn("tmux new-session", apps["<Super>Return"])
        self.assertIn("shortcuts.sh", apps["<Super>slash"])
        self.assertIn("-config /etc/bureau/rofi.rasi -show drun", apps["<Super>d"])
        self.assertEqual(apps["<Super>b"], "chromium")
        self.assertEqual(wm["<Alt>F4"], "close_window_key")
        self.assertEqual(wm["<Super>Left"], "tile_left_key")
        guide = (ROOT / "usr/local/share/bureau/shortcuts.sh").read_text()
        for key in ("Ctrl + I", "Alt + F1", "Alt + F4", "Super + B", "Escape,Super+slash"):
            self.assertIn(key, guide)

    def test_terminal_profile(self):
        terminal = self.channel("xfce4-terminal")
        self.assertEqual(terminal.find("property[@name='font-name']").get("value"), "Hack Nerd Font Mono 10")
        self.assertEqual(terminal.find("property[@name='color-background']").get("value").lower(), "#11111b")
        self.assertEqual(terminal.find("property[@name='dropdown-keep-above']").get("value"), "true")
        self.assertEqual(terminal.find("property[@name='dropdown-width']").get("value"), "100")
        self.assertEqual(terminal.find("property[@name='dropdown-height']").get("value"), "42")
        picker = "/usr/local/share/bureau/pick.fish"
        self.assertTrue((ROOT / picker.lstrip("/")).is_file())
        tmux = (ROOT / "etc/tmux.conf").read_text()
        for mode in ("session", "window", "pane"):
            self.assertIn(f"fish {picker} {mode}", tmux)

    def test_operator_preferences(self):
        rules = (ROOT / "etc/tmpfiles.d/bureau.conf").read_text().splitlines()
        for target, source in (
            (".config/VSCodium/User/settings.json", "/usr/local/share/bureau/vscodium/settings.json"),
            (".config/sqlitebrowser/sqlitebrowser.conf", "/etc/bureau/sqlitebrowser.conf"),
            (".local/share/com.trivium.app/theme.json", "/etc/bureau/trivium-theme.json"),
        ):
            self.assertIn(f"C /home/operator/{target} 0600 operator operator - {source}", rules)

        # Trivium's preference schema depends on the pinned release.
        trivium = tomllib.loads(tools.LOCK.read_text())["trivium"]
        self.assertIn("/releases/download/0.8.0/", trivium["url"])
        theme = loads((ROOT / "etc/bureau/trivium-theme.json").read_text())
        self.assertEqual(theme, {"theme": "trivium"})

        sqlite = configparser.ConfigParser(interpolation=None)
        sqlite.read(ROOT / "etc/bureau/sqlitebrowser.conf")
        self.assertEqual(sqlite["%General"]["appStyle"], "1")
        self.assertEqual(sqlite["databrowser"]["reg_bg_colour"], "#11111b")
        self.assertEqual(sqlite["syntaxhighlighter"]["background_colour"], "#11111b")

    def test_vscodium_defaults(self):
        settings = loads((ROOT / "usr/local/share/bureau/vscodium/settings.json").read_text())
        self.assertEqual(settings["window.zoomLevel"], -0.5)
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
        self.assertEqual(colors["editor.background"].lower(), "#050716")
        self.assertEqual(colors["editor.foreground"].lower(), "#e8eaf2")
        self.assertEqual(colors["sideBar.background"].lower(), "#11111b")
        self.assertEqual(colors["tab.activeForeground"].lower(), "#ffffff")
        self.assertEqual(colors["editorError.foreground"].lower(), "#f29b9b")
        self.assertEqual(colors["editorWarning.foreground"].lower(), "#f0c879")
        self.assertEqual(colors["terminalCommandDecoration.successBackground"].lower(), "#81d0a5")

    def test_english_session_in_utc(self):
        self.assertEqual((ROOT / "etc/locale.conf").read_text().strip(), "LANG=C.UTF-8")
        self.assertEqual((ROOT / "etc/localtime").readlink(), Path("/usr/share/zoneinfo/UTC"))

    def test_icon_theme(self):
        shared = ROOT / "usr/share"
        config = configparser.ConfigParser()
        config.read(ROOT / "etc/gtk-3.0/settings.ini")
        icons = shared / "icons" / config["Settings"]["gtk-icon-theme-name"] / "scalable/apps"
        names = {icon.stem for icon in icons.glob("*.svg")}
        expected = {
            "bureau-menu", "org.xfce.thunar", "folder", "user-home", "trivium", "codium",
            "org.xfce.terminal", "nvim", "chromium", "org.wireshark.Wireshark", "sqlitebrowser",
            "imhex", "bureau-help", "bureau-power", "applications-accessories", "applications-system",
            "applications-development", "applications-internet", "preferences-desktop", "xfsm-logout",
            "xfsm-reboot", "xfsm-shutdown", "xfsm-suspend", "xfsm-hibernate", "xfsm-switch-user",
        }
        self.assertFalse(expected - names)
        notices = shared / "licenses/bureau-icons"
        notice = (notices / "NOTICE").read_text()
        for name in names:
            self.assertIn(name, notice)
            svg = ET.parse(icons / f"{name}.svg").getroot()
            self.assertEqual(svg.get("viewBox"), "0 0 32 32")
            self.assertEqual(svg.get("fill"), "#d9dfe7")
        self.assertTrue((icons / "utilities-terminal.svg").samefile(icons / "org.xfce.terminal.svg"))
        self.assertIn("@carbon/icons", notice)
        self.assertIn("Apache License", (notices / "LICENSE").read_text())

    def test_horizon_icon(self):
        horizon = ET.parse(tools.ROOT / "branding/horizon.svg").getroot()
        icon = ET.fromstring(wallpaper.wordmark())
        self.assertEqual(len(icon), 1)
        self.assertEqual(ET.tostring(icon[0]), ET.tostring(horizon.find("./*[@id='wordmark']")))
        x, y, width, height = map(float, icon.get("viewBox").split())
        self.assertEqual(width, height)
        self.assertAlmostEqual(2 * x + width, float(horizon.get("width")))
        self.assertAlmostEqual(2 * y + height, float(horizon.get("height")))

    def test_horizon_wallpaper(self):
        png = (tools.ROOT / "branding/wallpaper.png").read_bytes()
        self.assertEqual(struct.unpack(">II", png[16:24]), (3840, 2160))
        background, logo = ET.fromstring(wallpaper.wallpaper(1920, 1080, 16))
        self.assertEqual([layer.get("fill") for layer in background],
                         ["#0c111b", "#11243b", "#193557", "#0f1b2c"])
        self.assertEqual(logo.findtext(".//{*}title"), "SIPDEP Bureau")
        self.assertEqual(logo.get("transform"), "translate(0.0 0.0) scale(0.5)")
        # A 4:3 VM should keep the logo centered without stretching it.
        _, logo = ET.fromstring(wallpaper.wallpaper(1280, 960, 12))
        self.assertEqual(logo.get("transform"), "translate(160.0 210.0) scale(0.25)")
