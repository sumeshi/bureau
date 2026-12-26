# SIPDEP Bureau

SIPDEP Bureau is an Arch Linux live ISO for forensic analysis and log review in an x86_64 virtual machine. The operator works with data that has already been collected. Acquisition and preservation are outside the scope of the project.

![SIPDEP Bureau desktop](docs/desktop.png)

[Drop-down terminal](docs/terminal.png) | [4K wallpaper](branding/wallpaper.png) | [Tools and roadmap](ROADMAP.md)

Both screenshots show the live ISO running Plasma on Wayland in a UEFI QEMU guest with networking disabled.

## Using the live session

The desktop signs in as `operator` and displays times in UTC. **Save results on a separate work disk.** Changes in the live home directory disappear on reboot. The default writable overlay is 256 MiB. For a larger temporary workspace, add `cow_spacesize=1G` to the boot options on a VM with sufficient RAM.

- Press **F12** to show or hide Yakuake. Fish starts tmux in the terminal so work continues while the window is hidden.
- Search filenames with `fd`, text with `rg` and documents with `rga`. Type `ll` for a long listing with directories first.
- Use Neovim in the terminal or open VSCodium with `codium`. The panel also provides shortcuts to Dolphin and Trivium.

To convert a Windows event log to JSON Lines and inspect the first ten records, run the following commands in a writable directory.

```sh
evtx2json Security.evtx --format jsonl -o events.jsonl
qlt load events.jsonl - head 10 - show --format jsonl
```

Open the same file in Trivium to review and annotate the events. This workflow runs locally without an Elasticsearch server.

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
| `make check-iso ISO=path/to/image.iso` | Check both boot entries, the live filesystem checksum, package list, tool lock file and desktop settings. |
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
iso=$(find out -name 'sipdep-bureau-*-x86_64.iso' | sort | tail -n 1)
make check-iso ISO="$iso"
qemu-system-x86_64 -cpu max -m 4G -smp 2 -vga virtio -nic none -boot d -cdrom "$iso"
```

For UEFI, select OVMF firmware in your VM settings. Leave Secure Boot disabled. Both boot entries set the default systemd service startup timeout to five minutes. This gives the namespace resource manager time to initialize under CPU emulation. Enable hardware virtualization when available. With software emulation, Plasma can show a black screen for several minutes while it starts.

## Maintaining the profile

- [tools.lock.toml](manifests/tools.lock.toml) pins release URLs, SHA-256 digests and command names. Check upstream digests and redistribution terms on each update, then run `make smoke`.
- [packages.x86_64](archiso/packages.x86_64) lists guest packages. [pacman.conf](archiso/pacman.conf) pins both core and extra to the same [Arch Linux Archive](https://archive.archlinux.org/) snapshot. Update them together.
- The staging script installs each release in `/opt/bureau/<name>/`, keeps its bundled notices and source files, and links the commands into `/usr/local/bin/`. A copy of the lock file lives in `/opt/bureau/`.
- [wallpaper.py](scripts/wallpaper.py) centers the [SIPDEP logo](https://github.com/sumeshi/sumeshi.github.io/blob/72792bdf39f903dc3f4aaa945be19952a774c445/img/sipdep.svg) on the blog's `#0C111B` background. The [Bureau icon theme](archiso/airootfs/usr/share/icons/Bureau) uses Breeze for icons it does not define.

The repository code is available under the [MIT License](LICENSE). The logo and bundled software have their own terms. See the [release checklist](ROADMAP.md#before-distribution) before redistributing an image.
