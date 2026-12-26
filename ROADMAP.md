# SIPDEP Bureau roadmap

Bureau is the workstation assigned to Investigator A in a fictional state bureau. The operator reads case files, narrows down events and records findings inside a VM. The desktop should feel spare and purposeful. Before adding a tool, name one task the current set cannot handle well.

## First prototype

- [x] Prepare an Arch Linux x86_64 live profile for BIOS and UEFI.
- [x] Set up Plasma 6 and KWin with a single bottom panel and a small, centered logo.
- [x] Configure the `operator` account, Fish, Yakuake on F12, tmux and Neovim.
- [x] Pin Linux releases of the SIPDEP tools and VSCodium for offline use.
- [x] Resolve the package list against a dated Arch Linux Archive snapshot.
- [x] Build the live ISO and inspect its contents.
- [x] Boot the kernel from both BIOS and UEFI in QEMU.
- [x] Verify automatic Wayland sign-in as `operator`, the desktop, the F12 toggle and `qlt --version` in the offline UEFI guest.
- [ ] Repeat the full desktop test with BIOS and measure startup on a hardware-accelerated VM.
- [ ] Launch Trivium and VSCodium without a network connection and open a sample log.
- [ ] Write output to a separate virtual disk and reopen it after a reboot.

The first test build used archiso 92-1 and the 2026-12-20 Arch Linux Archive snapshot. The ISO contains 630 Arch packages and the nine releases in the tool lock file.

## Current tools

| Task | Tools |
| --- | --- |
| Find and extract files from NTFS images | ntfsfind, ntfsdump |
| Convert EVTX, MFT, Prefetch and Registry records | evtx2es, mft2es, prefetch2es, reg2es and their `*2json` commands |
| Transform CSV and JSONL data | Quilt (`qlt`) |
| Read logs, annotate events and review timelines | Trivium |
| Search paths, text and documents | fd, ripgrep, ripgrep-all |
| List files, unpack archives and inspect file types and strings | eza, 7-Zip, file, strings |
| Query JSON, YAML and SQLite files | jq, Mike Farah's yq, sqlite3 |
| Run commands, manage sessions and write scripts | Fish, tmux, Python |
| Edit files in a terminal or a graphical workspace | Neovim, VSCodium |

## Desktop icons under consideration

IBM Carbon is the preferred candidate for the next trial. Compare monochrome icons at 24 px, then check them on the live panel before changing the theme. Start with the launcher, Dolphin, Trivium and VSCodium. Check the terminal and Neovim at the same size. Keep the current theme for the first VM trial.

| Candidate | What to evaluate | License |
| --- | --- | --- |
| [IBM Carbon](https://github.com/carbon-design-system/carbon/tree/main/packages/icons) | Square launcher grid and thin outlines | [Apache 2.0](https://github.com/carbon-design-system/carbon/blob/main/LICENSE) |
| [Google Material Symbols Sharp](https://github.com/google/material-design-icons) | Angular corners and stronger strokes at small sizes | [Apache 2.0](https://github.com/google/material-design-icons/blob/master/LICENSE) |
| [Phosphor Regular](https://github.com/phosphor-icons/core) | Open shapes and small-size legibility | [MIT](https://github.com/phosphor-icons/core/blob/main/LICENSE) |

The optional Bureau Mono preview uses the 32 px SVGs from `@carbon/icons` 11.94.0. The source icons are `switcher`, `folder`, `document--view`, `code`, `terminal` and `edit`, with a shared foreground of `#D9DFE7`. The preview stays outside the live image.

For distribution, pin the source version and keep the license and copyright notices with the icons. For Apache-licensed assets, preserve applicable NOTICE entries and mark modified files. Use generic symbols to avoid brand marks.

## Next candidates

| Task | Candidate and conditions |
| --- | --- |
| Analyze saved packet captures | Prioritize **Wireshark and TShark** for interactive and batch analysis. |
| Inspect file systems and E01 images | Evaluate The Sleuth Kit and libewf's ewfinfo, ewfmount, ewfexport and ewfverify. Exclude acquisition commands. |
| Query larger datasets and browse databases | DuckDB and DB Browser for SQLite. |
| Inspect file internals | ExifTool, YARA-X and ImHex. Test Magika on samples that `file` cannot identify and check offline model availability. |
| Review web content | Start with Firefox. Add Chromium if a second rendering engine is needed. |
| Search indexed events | Pin an Elasticsearch version compatible with the `*2es` commands. Require a local, authenticated single node, a separate work disk and manual startup. Review Elastic License 2.0. |
| Run containers | Docker Engine (CE), CLI and Compose with manual startup. Leave container images out of the ISO. |
| Analyze memory images | Review the Volatility 3 license and symbol redistribution terms. |
| Improve VM integration | Measure resizing and graphics performance before selecting guest packages. Keep automatic shared-folder mounts off. |

## EZ Tools preparation

Keep EZ Tools and .NET out of the initial image. Use the following projects to test the Linux build process when a sample calls for information missing from an existing parser.

| Command | Source | Build target |
| --- | --- | --- |
| EvtxECmd | [sumeshi/evtx](https://github.com/sumeshi/evtx) | `EvtxECmd/EvtxECmd.csproj` |
| MFTECmd | [EricZimmerman/MFTECmd](https://github.com/EricZimmerman/MFTECmd) | `MFTECmd/MFTECmd.csproj` |
| PECmd | [EricZimmerman/PECmd](https://github.com/EricZimmerman/PECmd) | `PECmd/PECmd.csproj` |
| RECmd | [EricZimmerman/RECmd](https://github.com/EricZimmerman/RECmd) | `RECmd/RECmd.csproj` |

1. Pin the upstream commit, .NET SDK and NuGet dependencies. Keep Linux build changes small.
2. Try a framework-dependent publish for `net10.0` and `linux-x64`. Check how each tool locates maps, plugins and batch files.
3. Compare results, test offline operation and review redistribution terms for each artifact before adding it to the lock file.

Other candidates include AmcacheParser, AppCompatCacheParser, JLECmd, LECmd, RBCmd, SBECmd, SrumECmd, WxTCmd, bstrings and RecentFileCacheParser.

## Deferred or excluded

- Revisit lnav, Miller, VisiData, Zeek, GHex, CyberChef and Kibana when a specific workflow requires one.
- Leave Hayabusa, Chainsaw, Plaso / log2timeline, RegRipper, Dissect, Hindsight, python-evtx, JupyterLab, classic YARA and the full libyal suite out of the initial profile.
- Keep pandas and Polars out of the system Python environment. Track libraries bundled with tools such as Quilt separately.
- Use the maintained eza successor to exa. Keep a single desktop and a single drop-down terminal.

## Before distribution

- [ ] Record the package snapshot and builder versions and rebuild from the pinned inputs. Revisit NixOS if the Arch workflow proves difficult to maintain.
- [ ] Measure VM startup time, idle memory use and ISO size.
- [ ] Review redistribution terms for binaries, dependencies, fonts, branding and icons. Supply required source code, license texts, notices and build instructions.
- [ ] Publish dated releases as needed. Include the package list, lock file, SBOM, SHA-256 checksums and signatures.
