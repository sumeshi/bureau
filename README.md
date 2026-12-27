# SIPDEP Bureau

An Arch Linux live ISO for forensic analysis and log review in an x86_64 virtual machine. Work with previously collected data. Acquisition and preservation are outside the scope of the project.

![SIPDEP Bureau on Xfce](docs/desktop.png)

[Applications](docs/applications.png) | [File manager](docs/windows.png) | [Search](docs/launcher.png) | [Terminal and Fastfetch](docs/terminal.png) | [Log out](docs/logout.png) | [Trivium](docs/trivium.png) | [VSCodium](docs/vscodium.png) | [4K wallpaper](branding/wallpaper.png) | [Tools and roadmap](ROADMAP.md)

Bureau uses Xfce on X11. Development takes place on [`develop`](https://github.com/sumeshi/bureau/tree/develop). The screenshots show Bureau in QEMU. The terminal screenshot previews the current layout on a live ISO. Some other screenshots show an earlier wallpaper.

## Download a development image

Each push to `develop` starts a [GitHub Actions build](https://github.com/sumeshi/bureau/actions?query=branch%3Adevelop). Sign in to GitHub with read access to the repository, open a successful **Build live ISO** run and scroll to **Artifacts**. Downloads expire after seven days.

- Download `sipdep-bureau-xfce-*.iso` directly. Its name contains the UTC build date and the first 12 characters of the commit ID.
- Download `bureau-metadata` from the same run. It contains the SHA-256 checksum, installed Arch package versions, both tool lock files, the EZ Tools dependency inventory and file checksums, and the upstream ImHex source archive.

Extract the metadata beside the ISO and verify the download.

```sh
sha256sum -c sipdep-bureau-xfce-*.iso.sha256
```

The build summary reports the image size. Aim for a compact image around 1 GB when practical. Preserve the analysis tools when their dependencies take the image over that target.

## Using the live session

Start with 2 virtual CPUs and at least 4 GiB of RAM. The desktop signs in as `operator` with an English interface and UTC clock. **Save results on a separate work disk.** The live home directory disappears on reboot. The temporary overlay grows on demand up to 1 GiB. Adjust `cow_spacesize` in the boot options to change this limit.

### VMware Workstation and Fusion

The image includes [open-vm-tools](https://github.com/vmware/open-vm-tools) and its X11 desktop plugin. If you want to transfer files, enable **Copy and paste** and **Drag and drop** under **Guest Isolation** or **Isolation** in the VM settings. The available options depend on your host and VMware product. Keep them disabled when the VM needs isolation.

Try a small file first. Copy it on the host, then paste in Thunar or right-click the desktop and select **Paste**. Dragging into a Thunar window is another option. Transfers use temporary guest storage. Use a separate work disk for large files and persistent results. Bureau leaves shared folders unmounted.

For troubleshooting, run `systemctl is-active vmtoolsd vmware-vmblock-fuse` in the guest. Both services should be active on VMware. Run `pgrep -a -u operator vmtoolsd` to check the Xfce user agent. The VMware services are skipped on other hypervisors.

### Desktop controls

1. Open **Applications** at the top left or press **Alt-F1**. Click an entry once to open it. For keyboard search, press **Super-D**, type part of a name and press **Enter**. You can also click a search result once.
2. The bottom panel opens **Thunar**, **Terminal**, **Trivium**, **VSCodium** and **Chromium**. It hides when a window covers it. Move the pointer to the bottom edge to bring it back.
3. Drag a title bar to move a window. Double-click it to maximize or restore. The buttons at the upper right minimize, maximize and close. Use the top task list to switch windows and the numbers **1–4** to switch workspaces.
4. Press **Ctrl-I** to open Xfce Terminal across the full screen width and the top 42% of the screen. Press it again to hide the terminal. The same tmux session returns with its input intact. The regular terminal button opens a separate session.
5. Click **?** on the top panel for a searchable guide. Type `window` or `terminal` to filter the list. Press **Esc** to close it. The power button opens the Xfce session dialog. Choose **Shut Down** to power off the VM.
6. Right-click the desktop to paste a file, create a folder or open a terminal. Files you put there appear on the desktop. Home, Trash and drive shortcuts stay hidden.

Open **Applications → Settings → Display** to adjust the VM resolution. Thunar starts in detailed list view. Use **Ctrl-Plus** and **Ctrl-Minus** to change the file icon size.

**Super** is the Windows or Command key. Enable keyboard capture in the VM if the host intercepts shortcuts. Xfce reserves **Ctrl-I** globally. To use it inside an editor, remove the binding in **Settings → Keyboard → Application Shortcuts** and keep **Super-Backtick**.

| Shortcut | Action |
| --- | --- |
| Super-/ | Toggle the shortcut guide. |
| Alt-F1, Super-D | Open the Applications menu or search for an application. |
| Alt-Tab, Super-Tab | Cycle through windows or search by title. |
| Super-Enter | Start a new terminal with tmux and Fish. |
| Ctrl-I, Super-Backtick | Toggle the drop-down terminal. |
| Super-E, Super-C, Super-B | Open Thunar, VSCodium or Chromium. |
| Super-Left, Super-Right | Place the current window on the left or right half of the screen. |
| Super-Up, Super-Down | Maximize or restore, or minimize. |
| Super-F, Alt-F4 | Toggle fullscreen or close the active window. |
| Super-1 through Super-4 | Switch workspace. Add Shift to send the current window there. |
| Super-Shift-E | Open the Xfce session dialog. |

### Finding installed tools

**Applications** uses Xfce's standard categories. Look under **Accessories** for Trivium, **Development** for ImHex and VSCodium, and **Internet** for Chromium and Wireshark. Use **Super-D** to search by application name across all categories. The five buttons on the bottom panel are shortcuts.

Xfce and Rofi discover visible `.desktop` launchers from the system and user application directories. Save a new user launcher under `~/.local/share/applications/`. For tools shipped in the ISO, use the package's launcher or add one under [usr/local/share/applications](archiso/airootfs/usr/local/share/applications).

For command-line tools, press **Ctrl-I** and run `ls /usr/local/bin` to list pinned commands. Run `pacman -Q` for installed Arch packages or `pacman -Ql sleuthkit | grep /usr/bin/` to find a package's commands. See the [tool inventory](ROADMAP.md#current-tools) for names and uses.

### Working with local data

| Task | Start here |
| --- | --- |
| Compare an event log and a report | Open Trivium and VSCodium. Use Super-Left and Super-Right to place them side by side. |
| Inspect a local HTML report | Press Super-B and use Ctrl-O in Chromium. |
| Rename a group of working copies | Select them in Thunar and press F2 or open **Accessories → Bulk Rename**. |
| Review a saved capture | Open Wireshark or run `tshark -r trace.pcapng -c 10`. |
| Examine an existing E01 image | Use `ewfinfo case.E01` and `mmls case.E01`. The Sleuth Kit can read EWF directly. |
| Browse databases | Launch DB Browser for SQLite, or use `sqlite3` or `duckdb` in a terminal. |
| Identify a file and inspect its bytes | Compare `file sample` with `magika sample`. Open the working copy in ImHex. |

Volatility 3 needs matching symbols for offline analysis. Docker Engine and Compose are installed. The daemon stays off and `operator` has no privileged socket access. No container images or Elasticsearch server are bundled.

### Eric Zimmerman's EZ Tools

Use these commands on local working copies. Each accepts `--help` and a lowercase command name such as `evtxecmd`.

| Artifact | Command |
| --- | --- |
| Windows event logs | `EvtxECmd` |
| NTFS records and journals | `MFTECmd` |
| Registry hives | `RECmd` |
| Registry transaction log replay to a working copy | `rla` (also `RLA`) |
| ShimCache entries in a SYSTEM hive | `AppCompatCacheParser` |
| ASCII and UTF-16LE strings with offsets and search filters | `bstrings` |
| Prefetch | `PECmd` |
| Shortcuts and Jump Lists | `LECmd`, `JLECmd` |
| Recycle Bin metadata | `RBCmd` |
| Amcache inventory | `AmcacheParser` |

From a directory containing a copy of `System.evtx` and the `SYSTEM` hive, run the following commands. Keep matching Registry transaction logs next to the hive. Review the terminal messages for skipped records before using the results.

```sh
mkdir -p ./reports
EvtxECmd -f ./System.evtx --csv ./reports
RECmd -f ./SYSTEM --bn /opt/bureau/eztools/RECmd/BatchExamples/BasicSystemInfo.reb --csv ./reports
rla -f ./SYSTEM --out ./reports/replayed
AppCompatCacheParser -f ./SYSTEM --csv ./reports
bstrings -f ./SYSTEM --off -o ./reports/strings.txt
```

EvtxECmd loads 474 local maps. RECmd includes 20 batch examples and [12 plugins](scripts/eztools.py). RECmd can apply transaction logs in memory. Use `rla` to write a separate hive for tools that cannot replay logs. A ShimCache entry alone does not prove a program ran.

Bureau builds all eleven commands without Exceptionless crash reporting. Errors stay local. The image supplies the maps, plugins and batch files, so `--sync` is disabled. See [EZ Tools redistribution](docs/eztools-licenses.md) for the build changes and notices.

### Terminal and search

Run `fastfetch` to show the SIPDEP Bureau wordmark above the system details. The two-color ASCII logo fits the default 80-column terminal. Run `cat /etc/os-release` for the image ID and build date. The live profile keeps shell startup quiet. **About Xfce** shows SIPDEP Bureau as the OS name and Arch Linux as the distributor of the packaged Xfce build.

Use `fd` to find files, `rg` to search text and `rga` to search documents. Inspect a file with `bat`, browse directories with `spf` (Superfile) and review Git changes with `lazygit`. Edit with `nvim` or `codium`.

| In Fish | Action |
| --- | --- |
| Ctrl-R, Ctrl-T, Alt-C | Search history, insert a path or change directories with fzf. |
| `z name`, `zi` | Jump to a visited directory or choose one interactively. |
| `ll`, `la`, `llt`, `llg` | Expand to eza listings with details, hidden files, a tree or Git status. |

Fish keeps the standard editing keys and the usual `ls`, `cat` and `cd` commands. Run `fish_vi_key_bindings` to enable vi mode with `jj` to leave insert mode. Run `fish_default_key_bindings` to restore the defaults.

In tmux, press **Ctrl-B** or **Ctrl-A**, release it, then press one of the keys below. Press the same prefix twice to send it to the application.

| After the prefix | Action |
| --- | --- |
| `c`, `\|`, `-` | Open a window, split left and right or split top and bottom in the current directory. |
| `h`, `j`, `k`, `l` | Move left, down, up or right between panes. |
| `s`, `w`, `f` | Search sessions, windows or panes with a preview. Press Enter to switch or Esc to cancel. |
| `?` | List key bindings. |

To convert a Windows event log to JSON Lines and inspect the first ten records, run the following commands in a writable directory.

```sh
evtx2json Security.evtx --format jsonl -o events.jsonl
qlt load events.jsonl - head 10 - show --format jsonl
```

Open the same file in Trivium to review and annotate the events. This workflow runs locally without an Elasticsearch server.

## Reviewing logs in VSCodium

Open a file with `codium events.json`. The **SIPDEP Bureau** theme uses dark backgrounds, neutral syntax colors and Hack Nerd Font Mono. Errors appear in red, warnings in yellow and successful commands in green. Tabs, line numbers, encoding and line endings stay visible. The menu, Activity Bar, Explorer and editor controls are available. AI features and the layout controls in the title bar are disabled. Open a directory with `codium path/to/folder` to browse its files.

| Shortcut | Action |
| --- | --- |
| Ctrl-Shift-E, Ctrl-Shift-F | Open Explorer or Search. |
| Ctrl-B | Toggle the side bar. |
| Ctrl-K, then Ctrl-T | Switch color themes. |
| Ctrl-, | Edit user settings. |

The [color theme](branding/theme-bureau) ships with the editor and works offline. At startup, systemd copies the [default settings](archiso/airootfs/usr/local/share/bureau/vscodium/settings.json) to `~/.config/VSCodium/User/settings.json` only if the file is missing. User changes last for the live session.

## Building an ISO

Use an x86_64 Arch Linux builder with a current package keyring and support for user namespaces and mounts. Run the build from the repository root with Python 3.12 or newer, GNU Make and Bash. The tests and profile build use Inkscape and Pillow to render the wordmark.

```sh
sudo pacman -Syu --needed archiso archlinux-keyring diffutils git make python inkscape python-pillow
make test
make iso
```

On Ubuntu 24.04, install `make`, `python3`, `inkscape` and `python3-pil` to run `make test PYTHON=/usr/bin/python3` with the system Python.

| Target | Result |
| --- | --- |
| `make test` | Check both lock files, extraction, reporting removal and desktop settings offline. |
| `make fetch` | Download missing Linux releases and notices and verify their SHA-256 digests. |
| `make verify` | Check the cached files offline. |
| `make profile` | Fetch and verify the tools, then stage a fresh profile in `build/profile/`. |
| `make smoke` | Run pinned commands, check sample exports and test the launchers, permissions and AppImage runtimes. |
| `make iso` | Stage the profile and run `mkarchiso` in a fresh work directory. The image goes in `out/`. |
| `make check-iso ISO=path/to/image.iso` | Report the size and check both boot entries, the live filesystem checksum, package list, tool lock files, EZ Tools launchers and desktop settings. |
| `make wallpaper` | Regenerate the checked-in wallpaper with Inkscape. |

The ISO check compares generated files with the matching `build/profile/` from the build. It uses `xorriso`, `unsquashfs`, `cmp` and `diff` and needs temporary space roughly equal to the ISO size. The smoke test runs on x86_64 Linux and needs the shared libraries used by VSCodium. Test the desktop and boot loaders separately in a VM.

A restricted container can download the archive packages yet still deny the mounts required by `pacstrap`. In that case, build in an Arch VM.

If the builder requires root for the mount operations, run `make profile` as a regular user first. Then run the following command on a dedicated Arch builder.

```sh
work=$(mktemp -d "$PWD/build/work.XXXXXXXX")
sudo mkarchiso -v -r -w "$work/archiso" \
  -o "$PWD/out" "$PWD/build/profile"
```

## Trying the image in QEMU

Install `qemu-desktop` on an Arch host for the graphical test. This BIOS example starts the most recent image without a network interface or a host disk attached.

```sh
iso=$(find out -name 'sipdep-bureau-xfce-*-x86_64.iso' | sort | tail -n 1)
make check-iso ISO="$iso"
qemu-system-x86_64 -cpu max -m 4G -smp 2 -vga virtio -nic none -boot d -cdrom "$iso"
```

For UEFI, select OVMF firmware in your VM settings. Leave Secure Boot disabled. Both boot entries set the default systemd service startup timeout to five minutes. This gives the namespace resource manager time to initialize under CPU emulation. Enable hardware virtualization when available. Software rendering can delay the first launch of graphical applications.

### Rebuilding EZ Tools

Git tracks the [source commits and checksums](manifests/eztools.lock.toml), [build steps](scripts/eztools.py), [crash reporting removal](scripts/eztools_offline.py), [serialization adapter](scripts/ez/BureauJson.cs) and [notices](branding/licenses/eztools/). The upstream archives, SDK and NuGet packages are fetched into the ignored `build/cache/` directory. A fresh checkout needs network access for the first fetch. Retain a verified copy of that directory with the matching Bureau commit if you need to rebuild the tools during an upstream outage. The Arch packages for the full ISO have a separate source.

Each `make profile` builds all eleven commands from the pinned inputs. Missing downloads and digest mismatches stop the build. The builder checks string offsets, transaction log replay and ShimCache output using disposable test files. The [ISO check](tests/iso.sh) compares the installed tools and notices with the tested profile before GitHub Actions uploads the image.

Each run includes `eztools.sha256` in `bureau-metadata`. Compare this file across builds to check the tool payload independently of ISO dates. To verify the files in a running guest, open a terminal in the directory containing the extracted metadata and run the following command.

```sh
manifest="$PWD/eztools.sha256"
(cd / && sha256sum --quiet -c "$manifest")
```

## Maintaining the profile

- The root filesystem uses Zstandard for fast decompression in a VM. The initramfs uses XZ to save space on both boot paths. The live root skips the kernel copy already provided to both boot loaders.
- The profile omits the Mail Reader shortcut and the Qt webcam capture and test utilities. The English VM profile also omits non-English message catalogs, most regional fonts, development headers, static libraries, man and info pages, Wi-Fi and hardware capture drivers. Some scripts may lack font coverage. Keep licenses and notices when changing the exclusions in `pacman.conf`.
- Trivium uses its bundled WebKit. Check that the AppImage opens offline after updating it. Keep the sandbox helpers installed.
- [tools.lock.toml](manifests/tools.lock.toml) pins release URLs, SHA-256 digests and command names. Check upstream digests and redistribution terms on each update, then run `make smoke`.
- [eztools.lock.toml](manifests/eztools.lock.toml) pins Eric Zimmerman's sources, the Linux x86_64 .NET SDK and every NuGet download by SHA-256. The builder needs glibc, ICU, OpenSSL and zlib. It restores from a local package feed and runs the commands before discarding the SDK. Only the shared .NET runtime is installed in the guest.
- [packages.x86_64](archiso/packages.x86_64) lists guest packages. [pacman.conf](archiso/pacman.conf) pins both core and extra to the same [Arch Linux Archive](https://archive.archlinux.org/) snapshot. Update them together.
- The staging script installs releases under `/opt/bureau/` and links the commands into `/usr/local/bin/`. The image carries both lock files in `/opt/bureau/`.
- Xfce uses [Horizon](branding/horizon.svg) as its default wallpaper. Run `make wallpaper` to render the 4K PNG. The design pairs the [SIPDEP wordmark](https://github.com/sumeshi/sumeshi.github.io/blob/72792bdf39f903dc3f4aaa945be19952a774c445/img/sipdep.svg) with a gray BUREAU subtitle above three overlapping blue planes.
- The [Bureau icon theme](archiso/airootfs/usr/share/icons/Bureau) uses [IBM Carbon icons](archiso/airootfs/usr/share/licenses/bureau-icons/NOTICE) under the [Apache License 2.0](archiso/airootfs/usr/share/licenses/bureau-icons/LICENSE) and falls back to Adwaita.
- [xfwm.py](scripts/xfwm.py) generates native Xfwm4 frames with a 22 px title bar and a 4 px resize border. The [Xfce defaults](archiso/airootfs/etc/bureau/xfce4) set 16 px panel icons and 18 px launcher icons.
- [os-release](archiso/airootfs/etc/os-release) identifies SIPDEP Bureau and declares `ID_LIKE=arch`. The upstream Arch metadata remains in `/usr/lib/os-release`. **About Xfce** uses the Horizon wordmark. The [Fastfetch renderer](scripts/fastfetch.py) samples the same SIPDEP lettering at build time and selects ASCII strokes by density and direction. The gray [BUREAU subtitle](branding/bureau.figlet) is pre-rendered with Lennert Stock's Cyberlarge font, converted to FIGlet by Kent Nassen. Regenerate it with `python3 -m pyfiglet -f cyberlarge BUREAU | head -n 3 > branding/bureau.figlet` using pyfiglet 1.0.4. Neither the normal build nor the guest needs pyfiglet.
- The [Trivium palette](https://github.com/sumeshi/trivium/blob/b2bbd06dd713c8ce7d01cc209f634f8d16783a61/definitions/themes/trivium.json) supplies the dark surfaces, text and status colors. Bureau uses white for focus. [First-login defaults](archiso/airootfs/etc/tmpfiles.d/bureau.conf) select the Trivium theme and DB Browser's dark style. Applications with their own rendering may use different colors.
- The Arch packages include the MIT notice for Superfile in `/usr/share/licenses/superfile/LICENSE` and the Hack Nerd Font terms in `/usr/share/licenses/ttf-hack-nerd/LICENSE.md`.

The repository code is available under the [MIT License](LICENSE). The logo and bundled software have their own terms. See the [release checklist](ROADMAP.md#before-distribution) before redistributing an image.
