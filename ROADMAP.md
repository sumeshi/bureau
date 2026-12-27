# SIPDEP Bureau roadmap

Bureau is the workstation assigned to Investigator A in a fictional state bureau. The operator reads case files, narrows down events and records findings inside a VM. The desktop should feel spare and purposeful. Before adding a tool, name one task the current set cannot handle well.

## Current profile

Bureau runs Xfce on X11. LightDM signs in as `operator`. Xfwm4 provides window controls and side-by-side placement. The top panel holds Applications, the task list, four numbered workspaces and the UTC clock. A small bottom panel with five [IBM Carbon icons](archiso/airootfs/usr/share/licenses/bureau-icons/NOTICE) hides when windows overlap it. Xfce builds the Applications menu from installed desktop entries. The menu and Rofi search both support single-click launch across all categories. Thunar starts in detailed list view. Dunst displays notifications. `Ctrl-I` toggles the full-width Xfce Terminal and `Super+/` opens the shortcut guide.

Keep the desktop and editor close to the Trivium palette. Use neutral selections and reserve red, yellow and green for status. Check the theme preference schema before updating Trivium.

The [Arch package list](archiso/packages.x86_64) uses a [dated archive snapshot](archiso/pacman.conf). The [tool lock file](manifests/tools.lock.toml) pins upstream Linux releases and checksums. Pushes to `develop` build a `sipdep-bureau-xfce-*.iso` artifact in [GitHub Actions](https://github.com/sumeshi/bureau/actions?query=branch%3Adevelop).

## Current tools

| Task | Tools |
| --- | --- |
| Inspect partitions, file systems and existing E01 images | The Sleuth Kit (`mmls`, `fls`, `icat`), libewf (`ewfinfo`, `ewfverify`, `ewfmount`, `ewfexport`) and FUSE 2 |
| Find and extract files from NTFS images | ntfsfind, ntfsdump |
| Convert EVTX, MFT, Prefetch and Registry records | evtx2es, mft2es, prefetch2es, reg2es and their `*2json` commands |
| Review Windows event logs, NTFS records, Registry hives and Prefetch | EvtxECmd, MFTECmd, RECmd and PECmd |
| Examine shortcuts, Jump Lists, Recycle Bin metadata and Amcache | LECmd, JLECmd, RBCmd and AmcacheParser |
| Transform CSV and JSONL data | Quilt (`qlt`) |
| Read logs, annotate events and review timelines | Trivium |
| Search paths, text and documents | fd, ripgrep, ripgrep-all |
| Browse directories and preview files in the terminal | Superfile (`spf`), eza, bat, zoxide |
| Identify and unpack files | `file`, Magika 1.1.0 with its embedded model, 7-Zip |
| Inspect metadata, strings and bytes | ExifTool, `strings`, ImHex 1.38.1 |
| Match local files against rules | YARA-X 1.25.0 (`yr`) |
| Analyze saved packet captures | Wireshark and TShark |
| Analyze memory images | Volatility 3 (`vol`, `volshell`) with case-specific symbols supplied separately |
| Transform JSON and YAML | jq, Mike Farah's yq |
| Query tabular data and browse databases | DuckDB, sqlite3, DB Browser for SQLite |
| Review web content | Chromium |
| Run containers on demand | Docker Engine (CE), Docker CLI and Compose |
| Run commands, search history, manage sessions and write scripts | Fish, fzf, tmux, Python |
| Show guest and system information | Fastfetch |
| Transfer files on VMware Workstation and Fusion | open-vm-tools with the X11 user agent and vmblock FUSE |
| Review Git changes | Git, lazygit |
| Edit files in a terminal or a graphical workspace | Neovim, VSCodium |

EWF support covers analysis of previously collected images. The profile excludes `ewfacquire` and `ewfacquirestream`. ImHex includes its own YARA rules plugin. YARA-X is the only standalone rules CLI.

The ISO contains no container images. Docker starts manually and `operator` stays outside the `docker` group. Plan for administrator access and a separate work disk before running local containers.

## VM validation

The earlier [Plasma prototype](https://github.com/sumeshi/bureau/tree/d94217f0e8eeb8c259e5860b2707a9a7b32f0fed) booted the kernel under BIOS and UEFI in QEMU. Its offline UEFI guest passed sign-in, desktop, F12 and Quilt checks. The [i3 prototype](https://github.com/sumeshi/bureau/tree/2bda6eb1f20a7685324c1783a7c9e989adf7c0d9) passed offline sign-in, workspace switching, launcher and F12 checks.

- [ ] Boot the Xfce ISO under BIOS and UEFI. Check sign-in, window controls, shortcuts and the drop-down terminal.
- [ ] Launch Trivium and VSCodium offline and open a sample log.
- [ ] Browse an E01 image, open a saved packet capture and analyze a memory image with local symbols.
- [ ] Write output to a separate virtual disk and reopen it after a reboot.
- [ ] Compare startup, idle RAM and resizing across desktops on the same hardware-accelerated VM.
- [ ] Test host-to-guest and guest-to-host file transfers on VMware Workstation and Fusion. Check clipboard, drag and drop, guest isolation and automatic resizing.
- [ ] Check key capture, clipboard behavior and display scaling on additional hypervisors. Keep automatic shared-folder mounts off.

## Next candidates

| Task | Candidate and conditions |
| --- | --- |
| Search indexed events | Pin an Elasticsearch version compatible with the `*2es` commands. Require a local, authenticated single node, a separate work disk and manual startup. Review Elastic License 2.0. |
| Improve VM integration | Compare scaling, resizing and graphics performance on other hypervisors before adding guest packages. |

## EZ Tools follow-up

The [eight installed commands](README.md#eric-zimmermans-ez-tools) use the [pinned Eric Zimmerman sources](manifests/eztools.lock.toml). Review [redistribution terms](docs/eztools-licenses.md) and compare sample output with upstream before updating the image.

| Candidate | Task to evaluate |
| --- | --- |
| [bstrings](https://github.com/EricZimmerman/bstrings) | Filter strings by encoding and built-in patterns. |
| [RLA](https://github.com/EricZimmerman/RECmd/tree/master/rla) | Save a working copy of a hive after replaying its transaction logs for another parser. |
| [SQLECmd](https://github.com/EricZimmerman/SQLECmd) | Run mapped queries against local SQLite databases. |
| [AppCompatCacheParser](https://github.com/EricZimmerman/AppCompatCacheParser) | Extract ShimCache entries from the SYSTEM hive. |

## Deferred or excluded

- Keep Chromium as the single browser. Revisit Firefox if a workflow requires a second rendering engine.
- Revisit lnav, Miller, VisiData, Zeek, GHex, CyberChef and Kibana when a specific workflow requires one.
- Leave Hayabusa, Chainsaw, Plaso / log2timeline, RegRipper, Dissect, Hindsight, python-evtx, JupyterLab, the classic YARA CLI and the full libyal suite out of the initial profile.
- Keep pandas and Polars out of the system Python environment. Track libraries bundled with tools such as Quilt separately.
- Use the maintained eza successor to exa. Keep a single desktop and a single drop-down terminal.

## Before distribution

- [ ] Record the package snapshot and builder versions and rebuild from the pinned inputs. Revisit NixOS if the Arch workflow proves difficult to maintain.
- [ ] Measure VM startup time, idle memory use and ISO size.
- [ ] Review redistribution terms for binaries, dependencies, fonts, branding and icons. Supply required source code, license texts, notices and build instructions.
- [ ] Retain the Volatility Software License and copyright notices. Review terms for any custom integrations and symbol packs before distributing them.
- [ ] Publish dated releases as needed. Include the package list, lock file, SBOM, SHA-256 checksums and signatures.
