# SIPDEP Bureau

SIPDEP Bureau is an [Arch Linux](https://archlinux.org/) live ISO for forensic analysis and log review.
It is designed for x86_64 virtual machines and focuses on examining existing disk images, Windows artifacts and packet captures.

![SIPDEP Bureau desktop](docs/desktop.png)

## Why Bureau?

There are many more Linux distributions for digital forensics today than there used to be. While they support evidence collection across a wide range of hardware and offer a variety of analysis tools, relatively few focus on making day-to-day analysis more comfortable for investigators.

For day-to-day analysis, I need fast, convenient alternatives to traditional commands, such as `eza` for `ls`, `bat` for `cat`, `fd` for `find` and `ripgrep` for `grep`.

To avoid retyping the same commands and paths, I rely on command suggestions in `fish`, history search with `fzf` and quick access to frequently used directories with `zoxide`. I also need a Quake-style drop-down terminal to switch quickly between the shell and the GUI, and `tmux` to split my workspace into panes.

In the end, you still have to *brew* your own setup, one tool at a time. That can be fun in its own right, but it’s also tedious. For those of us who reinstall an OS at least 100 times a year, it’s a recurring headache.

Once you’ve customized a VM to your liking, it can be difficult to keep it up to date or move it to another environment. Sometimes a bug in the virtualization software can leave the virtual disk unbootable. Installing analysis tools directly on the host OS isn’t a safe alternative, either.

I built Bureau to solve these problems. I realize that the criteria I used to design Bureau are somewhat subjective. If yours are similar, you may find it useful.

## Download

Download the ISO from [GitHub Releases](https://github.com/sumeshi/bureau/releases) and boot it in your virtual machine.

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

Bureau’s source code is licensed under the [MIT License](LICENSE). The logo and third-party software included in the ISO have their own terms. See the [third-party notices](branding/licenses) and [additional notices](archiso/airootfs/usr/share/licenses).
