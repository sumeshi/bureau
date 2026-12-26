# SIPDEP Bureau (i3)

SIPDEP Bureau is an Arch Linux live ISO for forensic analysis and log review in an x86_64 virtual machine. The operator works with data that has already been collected. Acquisition and preservation are outside the scope of the project.

![SIPDEP Bureau desktop](docs/desktop.png)

[Launcher](docs/launcher.png) | [Drop-down terminal](docs/terminal.png) | [VSCodium](docs/vscodium.png) | [4K wallpaper](branding/wallpaper.png) | [Tools and roadmap](ROADMAP.md)

This branch runs i3 on X11 with a single top panel. The screenshots show a QEMU guest using the profile's packages and settings on a test disk. The [Plasma build](https://github.com/sumeshi/bureau/tree/develop) remains on `develop`.

## Download a development image

Each push to `i3` starts a [GitHub Actions build](https://github.com/sumeshi/bureau/actions?query=branch%3Ai3). Sign in to GitHub with read access to this repository, open a successful **Build live ISO** run and scroll to **Artifacts**. The downloads expire after seven days.

The complete ISO has a **1 GB limit (1,000,000,000 bytes)**, including BIOS and UEFI boot files. The checksum and manifests download separately.

- Download the `sipdep-bureau-i3-*.iso` file directly. Its name contains the UTC build date and the first 12 characters of the commit ID.
- Download `bureau-metadata` from the same run. It contains the SHA-256 checksum, the installed Arch package versions and the tool lock file.

To check the image, extract the metadata beside it and run the following command in that directory.

```sh
sha256sum -c sipdep-bureau-i3-*.iso.sha256
```

## Using the live session

The desktop signs in as `operator` and displays times in UTC. **Save results on a separate work disk.** Changes in the live home directory disappear on reboot. The default writable overlay is 256 MiB. For a larger temporary workspace, add `cow_spacesize=1G` to the boot options on a VM with sufficient RAM.

### Window controls

**Super** is the Windows or Command key. Enable keyboard capture in the VM if the host intercepts it.

1. Click **?** on the top panel or press **Super-/** to open the shortcut guide over your work. Type a word such as `terminal` or `float` to filter the list. Press **Esc** or **Super-/** to dismiss it.
2. Click **BUREAU** to launch an app or use the icons for Thunar, Alacritty, Trivium and VSCodium. New windows tile by default. Press **Super-Shift-Space** to float the current window, then hold Super and drag with the left mouse button to move it or the right button to resize it.
3. Press **F12** or **Super-Backtick** for a terminal on top of your application. Press either shortcut again to hide it. The same tmux session follows you between workspaces. Right-click the terminal icon for the same toggle. Opening the overlay leaves i3 fullscreen mode.
4. Click a window to focus it. The top panel shows its title. Click the title to switch windows or the **×** next to it to close that window. This is a Polybar control that asks i3 to close the displayed window. VSCodium has its own close button. **Super-Shift-Q** also works with the panel hidden.

The power button opens a menu with Cancel selected.

| Shortcut | Action |
| --- | --- |
| Super-/ | Toggle the searchable shortcut guide. |
| Super-D, Super-Tab | Search applications or open windows with Rofi. |
| Super-Enter, F12 | Start a tiled terminal or toggle the drop-down terminal. |
| Super-E, Super-C | Open Thunar or VSCodium. |
| Super-H/J/K/L | Focus left, down, up or right. Add Shift to move the window. |
| Super-1 through Super-9 | Switch workspaces. Add Shift to send the current window there. |
| Super-B, Super-V | Split horizontally or vertically for the next window. |
| Super-W, Super-T | Use tabs or return to a split layout. |
| Super-Shift-Space, Super-Space | Toggle floating or switch focus between floating and tiled windows. |
| Super-R, then H/J/K/L | Resize. Press Enter or Esc to finish. |
| Super-F, Super-Shift-Q | Toggle fullscreen or close the window. |
| Super-Shift-E | Open the power menu. |

To change the bindings during a session, edit `~/.config/i3/config` and press Super-Shift-C. The shortcut guide describes the defaults.

### Terminal and search

Alacritty starts tmux with Fish. **F12** brings the same terminal to the current workspace. Hiding it leaves the session running. Use `fd` to find files, `rg` to search text and `rga` to search documents. Inspect a file with `bat`, browse directories with `spf` (Superfile) and review Git changes with `lazygit`. Edit with `nvim` or `codium`.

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

Open a file with `codium events.json`. The **SIPDEP Bureau** theme uses the desktop background, amber highlights and Hack Nerd Font Mono. Tabs, line numbers, encoding and line endings stay visible. The menu, Activity Bar, Explorer and editor controls are available. AI features and the layout controls in the title bar are disabled. Open a directory with `codium path/to/folder` to browse its files.

| Shortcut | Action |
| --- | --- |
| Ctrl-Shift-E, Ctrl-Shift-F | Open Explorer or Search. |
| Ctrl-B | Toggle the side bar. |
| Ctrl-K, then Ctrl-T | Switch color themes. |
| Ctrl-, | Edit user settings. |

The [color theme](branding/theme-bureau) ships with the editor and works offline. At startup, systemd copies the [default settings](archiso/airootfs/usr/local/share/bureau/vscodium/settings.json) to `~/.config/VSCodium/User/settings.json` only if the file is missing. User changes last for the live session.

## Building an ISO

Use an x86_64 Arch Linux builder with a current package keyring and support for user namespaces and mounts. Run the build from the repository root with Python 3.12 or newer, GNU Make and Bash.

```sh
sudo pacman -Syu --needed archiso archlinux-keyring diffutils make python
make test
make iso
```

| Target | Result |
| --- | --- |
| `make test` | Check the lock file, extraction and desktop settings offline. |
| `make fetch` | Download missing Linux releases and notices and verify their SHA-256 digests. |
| `make verify` | Check the cached files offline. |
| `make profile` | Fetch and verify the tools, then stage a fresh profile in `build/profile/`. |
| `make smoke` | Run 11 command-line tools, process JSONL with Quilt, check the AppImage runtime and VSCodium CLI, and verify executable permissions. |
| `make iso` | Stage the profile and run `mkarchiso` in a fresh work directory. The image goes in `out/`. |
| `make check-iso ISO=path/to/image.iso` | Check the size limit, both boot entries, the live filesystem checksum, package list, tool lock file and desktop settings. |
| `make wallpaper` | Regenerate the checked-in wallpaper with Inkscape. |

The ISO check uses `xorriso`, `unsquashfs` and `cmp` and needs about 2 GiB of temporary space. The smoke test runs on x86_64 Linux and needs the shared libraries used by VSCodium. Test the desktop and boot loaders separately in a VM.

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
iso=$(find out -name 'sipdep-bureau-i3-*-x86_64.iso' | sort | tail -n 1)
make check-iso ISO="$iso"
qemu-system-x86_64 -cpu max -m 4G -smp 2 -vga virtio -nic none -boot d -cdrom "$iso"
```

For UEFI, select OVMF firmware in your VM settings. Leave Secure Boot disabled. Both boot entries set the default systemd service startup timeout to five minutes. This gives the namespace resource manager time to initialize under CPU emulation. Enable hardware virtualization when available. Software rendering can delay the first launch of graphical applications.

## Maintaining the profile

- The root filesystem and initramfs use XZ compression. Budget extra build time and CPU for decompression in software-emulated VMs. The live root skips the kernel copy already provided to both boot loaders.
- The English VM profile omits non-English message catalogs, most regional fonts, development headers, static libraries, man and info pages, Wi-Fi and hardware capture drivers. Some scripts may lack font coverage. Keep licenses and notices when changing the exclusions in `pacman.conf`.
- Trivium uses its bundled WebKit. Check that the AppImage opens offline after updating it. Keep the sandbox helpers installed.
- [tools.lock.toml](manifests/tools.lock.toml) pins release URLs, SHA-256 digests and command names. Check upstream digests and redistribution terms on each update, then run `make smoke`.
- [packages.x86_64](archiso/packages.x86_64) lists guest packages. [pacman.conf](archiso/pacman.conf) pins both core and extra to the same [Arch Linux Archive](https://archive.archlinux.org/) snapshot. Update them together.
- The staging script installs each release in `/opt/bureau/<name>/`, keeps its bundled notices and source files, and links the commands into `/usr/local/bin/`. A copy of the lock file lives in `/opt/bureau/`.
- [wallpaper.py](scripts/wallpaper.py) centers the [SIPDEP logo](https://github.com/sumeshi/sumeshi.github.io/blob/72792bdf39f903dc3f4aaa945be19952a774c445/img/sipdep.svg) on the blog's `#0C111B` background. The [Bureau icon theme](archiso/airootfs/usr/share/icons/Bureau) uses six [IBM Carbon icons](archiso/airootfs/usr/share/licenses/bureau-icons/NOTICE) under the [Apache License 2.0](archiso/airootfs/usr/share/licenses/bureau-icons/LICENSE) and falls back to Adwaita.
- The Arch packages include the MIT notice for Superfile in `/usr/share/licenses/superfile/LICENSE` and the Hack Nerd Font terms in `/usr/share/licenses/ttf-hack-nerd/LICENSE.md`.

The repository code is available under the [MIT License](LICENSE). The logo and bundled software have their own terms. See the [release checklist](ROADMAP.md#before-distribution) before redistributing an image.
