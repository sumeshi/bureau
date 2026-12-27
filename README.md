# SIPDEP Bureau

SIPDEP Bureau is an [Arch Linux](https://archlinux.org/) live ISO for forensic analysis and log review.
It is designed for x86_64 virtual machines and focuses on examining existing disk images, Windows artifacts and packet captures.

![SIPDEP Bureau desktop](docs/desktop.png)

## Why Bureau?

Forensic Linux distributions have come a long way. Many let you collect evidence from a wide range of hardware and give you plenty of ways to analyze it. I’ve found fewer that pay as much attention to the comfort of the person spending all day at the keyboard.

On a fresh install, I usually start with eza, bat, fd and ripgrep. I use fish for command suggestions, fzf to search my history and zoxide to jump between directories. I like being able to press **Ctrl+I** to bring up a terminal over my editor, split it into panes with tmux and hide it again without reaching for the mouse.

Setting all this up is fun the first few times. Some of us reinstall an operating system at least 100 times a year.

The more I customize a VM, the harder it gets to update or move to another machine. Sometimes a hypervisor bug leaves it unable to boot. I could install all those tools on my host OS, but opening untrusted files there is a risk I’d rather avoid.

I built Bureau so I could start with a fresh VM and get straight to work. The defaults reflect my own habits. If yours are anything like mine, I hope Bureau saves you some time.

SIPDEP stands for Sumeshi Information Preservation Department. I pictured a quiet office with a row of identical desks, one for each investigator. Bureau is the desk assigned to you.

## Download

**[Download from GitHub Releases](https://github.com/sumeshi/bureau/releases)**

The live session signs you in automatically as `operator`. Save your results to a separate drive before shutting down.

## Included Tools

| Task | Tools |
| --- | --- |
| Review logs and timelines | [Trivium](https://github.com/sumeshi/trivium), [Quilt](https://github.com/sumeshi/quilt), [VSCodium](https://vscodium.com/) |
| Inspect disk images | [The Sleuth Kit](https://www.sleuthkit.org/sleuthkit/), [libewf](https://github.com/libyal/libewf-legacy), [ntfsfind](https://github.com/sumeshi/ntfsfind), [ntfsdump](https://github.com/sumeshi/ntfsdump) |
| Analyze Windows artifacts | [EvtxECmd](https://github.com/EricZimmerman/evtx), [MFTECmd](https://github.com/EricZimmerman/MFTECmd), [RECmd](https://github.com/EricZimmerman/RECmd), [RLA](https://github.com/EricZimmerman/RECmd#rla), [PECmd](https://github.com/EricZimmerman/PECmd), [AppCompatCacheParser](https://github.com/EricZimmerman/AppCompatCacheParser), [AmcacheParser](https://github.com/EricZimmerman/AmcacheParser), [LECmd](https://github.com/EricZimmerman/LECmd), [JLECmd](https://github.com/EricZimmerman/JLECmd), [RBCmd](https://github.com/EricZimmerman/RBCmd) |
| Export Windows artifacts to JSON or Elasticsearch | [evtx2es / evtx2json](https://github.com/sumeshi/evtx2es), [mft2es / mft2json](https://github.com/sumeshi/mft2es), [prefetch2es / prefetch2json](https://github.com/sumeshi/prefetch2es), [reg2es / reg2json](https://github.com/sumeshi/reg2es) |
| Search text and inspect binaries | [ripgrep](https://github.com/BurntSushi/ripgrep), [ripgrep-all](https://github.com/phiresky/ripgrep-all), [bstrings](https://github.com/EricZimmerman/bstrings), [ImHex](https://imhex.werwolv.net/), [YARA-X](https://virustotal.github.io/yara-x/) |
| Identify files and inspect metadata | [Magika](https://github.com/google/magika), [ExifTool](https://exiftool.org/), [`file`](https://www.darwinsys.com/file/) |
| Query databases and structured data | [DuckDB](https://duckdb.org/), [SQLite](https://www.sqlite.org/), [DB Browser for SQLite](https://sqlitebrowser.org/), [jq](https://jqlang.org/), [yq](https://github.com/mikefarah/yq) |
| Analyze memory images | [Volatility 3](https://github.com/volatilityfoundation/volatility3) |
| Review packet captures | [Wireshark](https://www.wireshark.org/), [TShark](https://www.wireshark.org/docs/man-pages/tshark.html) |
| Work in the terminal | [fish](https://fishshell.com/), [tmux](https://github.com/tmux/tmux), [fzf](https://github.com/junegunn/fzf), [zoxide](https://github.com/ajeetdsouza/zoxide), [eza](https://github.com/eza-community/eza), [bat](https://github.com/sharkdp/bat), [fd](https://github.com/sharkdp/fd) |

## License

The Bureau source code is licensed under the [MIT License](LICENSE). The logo and bundled software have their own terms.

For example, Arch Linux distributes [Wireshark and TShark](https://github.com/wireshark/wireshark/blob/v5.0.1/README.md#license) under [GPLv2](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html) and [DB Browser for SQLite](https://github.com/sqlitebrowser/sqlitebrowser/blob/v3.13.1/LICENSE) under [GPLv3](https://www.gnu.org/licenses/gpl-3.0.html).

See the [third-party notices](branding/licenses) in this repository. The live session also includes license files in `/usr/share/licenses/` and `/opt/bureau/`.
