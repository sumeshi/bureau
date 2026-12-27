# SIPDEP Bureau

SIPDEP Bureau is an [Arch Linux](https://archlinux.org/) live ISO for forensic analysis and log review.
It is designed for x86_64 virtual machines and focuses on examining existing disk images, Windows artifacts and packet captures.

![SIPDEP Bureau desktop](docs/desktop.png)

## Why Bureau?

There are far more forensic Linux distributions today than there used to be. They let you collect evidence from a wide range of hardware and come with all sorts of tools for analyzing it. What I find frustrating is how few seem to consider what it’s like to spend an entire day working in one.

I rely on command-line tools like eza, bat, fd and ripgrep. I want fish to suggest commands as I type, fzf to help me find one I ran earlier and zoxide to take me back to a directory without typing out the whole path. I want a Quake-style drop-down terminal so I can switch between the shell and a graphical application with a keystroke, and tmux so I can split the terminal into panes.

To me, these are the basics of a comfortable working environment. Yet I almost always end up installing and configuring them myself.

I do enjoy tinkering with my setup. But for those of us who reinstall an OS at least 100 times a year, doing it all over again gets tedious.

Once you’ve customized a VM to your liking, keeping it up to date or moving it to another machine can be a pain. Sometimes a bug in the virtualization software leaves you with a virtual disk that won’t boot. I don’t feel safe installing those tools on my host OS and opening untrusted files there, either.

That’s why I built Bureau. I’ll admit that some of my choices are fairly arbitrary. If you look for the same things I do in an analysis environment, you might find it useful.

SIPDEP stands for Sumeshi Information Preservation Department. I pictured a quiet office with a row of identical desks, one for each investigator. Bureau is the desk assigned to you.

## Download

There is currently no public ISO on [GitHub Releases](https://github.com/sumeshi/bureau/releases). Distribution is on hold while I check the licenses and prepare the required sources and notices.

The live session signs you in automatically as `operator`. Save your results to a separate drive before shutting down.

## Included Tools

I’m gradually adding tools to Bureau. I don’t intend to cover every possible forensic task. I’d just like the tools we use most often to be there when we need them. Here’s what’s included so far.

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
