# SIPDEP Bureau

SIPDEP Bureau is an [Arch Linux](https://archlinux.org/) live ISO for forensic analysis and log review.
It is designed for x86_64 virtual machines and focuses on examining existing disk images, Windows artifacts and packet captures.

![SIPDEP Bureau desktop](docs/desktop.png)

## Why Bureau?

There are many more Linux distributions for digital forensics today than there used to be. They support evidence collection across a wide range of hardware and offer a variety of tools for analysis.

The choice is still limited when it comes to distributions that focus on making day-to-day analysis more comfortable for investigators.

For example, modern command-line tools written in Rust can make routine tasks faster and easier. `eza` and `bat` are alternatives to `ls` and `cat` that make directory listings and file contents easier to read. `fd` and `ripgrep` are fast alternatives to `find` and `grep` for locating files and searching their contents.

`fish` suggests commands as you type, `fzf` lets you search your command history with a few keystrokes, and `zoxide` lets you jump between directories. A Quake-style drop-down terminal lets you switch quickly between the shell and the GUI, and `tmux` lets you split your workspace into panes.

In the end, you usually have to install and configure all of this yourself. That can be fun in its own right, but it’s also tedious. For those of us who reinstall an OS at least 100 times a year, it’s a recurring headache.

Once you’ve customized a VM to your liking, it can be difficult to keep it up to date or move it to another environment. Sometimes a bug in the virtualization software can leave the virtual disk unbootable. Installing analysis tools directly on the host OS isn’t a safe alternative, either.

I built Bureau to solve these problems. I realize that the criteria I used to design Bureau are somewhat subjective. If yours are similar, you may find it useful.

## Download

There is currently no public ISO on [GitHub Releases](https://github.com/sumeshi/bureau/releases). Distribution is on hold while I check the licenses and prepare the required sources and notices.

The live session signs you in automatically as `operator`. Save your results to a separate drive before shutting down.

## Included Tools

I’m gradually expanding Bureau’s collection of preinstalled tools, with a focus on those commonly used in forensic analysis. The table below lists the current selection.

| Task | Tools |
| --- | --- |
| Review logs and timelines | [Trivium](https://github.com/sumeshi/trivium), [Quilt](https://github.com/sumeshi/quilt), [VSCodium](https://vscodium.com/) |
| Inspect disk images | [The Sleuth Kit](https://www.sleuthkit.org/sleuthkit/), [libewf](https://github.com/libyal/libewf-legacy), [ntfsfind](https://github.com/sumeshi/ntfsfind), [ntfsdump](https://github.com/sumeshi/ntfsdump) |
| Analyze Windows artifacts | [EvtxECmd](https://github.com/EricZimmerman/evtx), [MFTECmd](https://github.com/EricZimmerman/MFTECmd), [RECmd](https://github.com/EricZimmerman/RECmd), [RLA](https://github.com/EricZimmerman/RECmd#rla), [PECmd](https://github.com/EricZimmerman/PECmd), [AppCompatCacheParser](https://github.com/EricZimmerman/AppCompatCacheParser), [AmcacheParser](https://github.com/EricZimmerman/AmcacheParser), [LECmd](https://github.com/EricZimmerman/LECmd), [JLECmd](https://github.com/EricZimmerman/JLECmd), [RBCmd](https://github.com/EricZimmerman/RBCmd) |
| Export Windows artifacts to JSON or Elasticsearch | [evtx2es / evtx2json](https://github.com/sumeshi/evtx2es), [mft2es / mft2json](https://github.com/sumeshi/mft2es), [prefetch2es / prefetch2json](https://github.com/sumeshi/prefetch2es), [reg2es / reg2json](https://github.com/sumeshi/reg2es) |
| Search text and inspect binaries | [ripgrep](https://github.com/BurntSushi/ripgrep), [ripgrep-all](https://github.com/phiresky/ripgrep-all), [bstrings](https://github.com/EricZimmerman/bstrings), [ImHex](https://imhex.werwolv.net/), [YARA-X](https://virustotal.github.io/yara-x/) |
| Identify writing systems and language hints in text | [langscan](https://github.com/sumeshi/langscan) |
| Identify files and inspect metadata | [Magika](https://github.com/google/magika), [ExifTool](https://exiftool.org/), [`file`](https://www.darwinsys.com/file/) |
| Query databases and structured data | [DuckDB](https://duckdb.org/), [SQLite](https://www.sqlite.org/), [DB Browser for SQLite](https://sqlitebrowser.org/), [jq](https://jqlang.org/), [yq](https://github.com/mikefarah/yq) |
| Analyze memory images | [Volatility 3](https://github.com/volatilityfoundation/volatility3) |
| Review packet captures | [Wireshark](https://www.wireshark.org/), [TShark](https://www.wireshark.org/docs/man-pages/tshark.html) |
| Work in the terminal | [fish](https://fishshell.com/), [tmux](https://github.com/tmux/tmux), [fzf](https://github.com/junegunn/fzf), [zoxide](https://github.com/ajeetdsouza/zoxide), [eza](https://github.com/eza-community/eza), [bat](https://github.com/sharkdp/bat), [fd](https://github.com/sharkdp/fd) |

## License

The [MIT License](LICENSE) covers Bureau’s own code. The logo has separate terms. Each program in the ISO retains its own license. If you redistribute the ISO, you must meet the terms of each component, including any requirements to provide corresponding source code and notices.

For example, Arch Linux distributes [Wireshark and TShark](https://github.com/wireshark/wireshark/blob/v5.0.1/README.md#license) under [GPLv2](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html) and [DB Browser for SQLite](https://github.com/sqlitebrowser/sqlitebrowser/blob/v3.13.1/LICENSE) under [GPLv3](https://www.gnu.org/licenses/gpl-3.0.html).

See the [third-party notices](branding/licenses) and [additional notices](archiso/airootfs/usr/share/licenses/bureau) in this repository. The live session also includes license files in `/usr/share/licenses/` and `/opt/bureau/`.
