# SIPDEP Bureau

SIPDEP Bureau is an Arch Linux live ISO for forensic analysis and log review.
It is designed for x86_64 virtual machines and focuses on examining existing disk images, Windows artifacts and packet captures.

![SIPDEP Bureau desktop](docs/desktop.png)

## Why Bureau?

Many forensic Linux distributions focus on acquiring evidence across a wide range of hardware. I built Bureau for the work that follows.

A separate VM helps me keep case files and command history apart from my everyday work, especially when the data comes from a potentially compromised system. It also gives me a place to install tools without changing my host OS.

I want that VM to feel familiar every time I boot it. In Bureau, I can search a directory of logs with ripgrep, open a file in VSCodium and press **Ctrl+I** to bring up a terminal over the editor. Fish suggests commands as I type, and tmux keeps several searches running side by side.

SIPDEP stands for [Sumeshi Information Preservation Department](https://sumeshi.github.io/). I pictured a quiet office with a row of identical desks, one for each investigator. Bureau is the desk assigned to you.

## Download

**[Download from GitHub Releases](https://github.com/sumeshi/bureau/releases)**

The live session signs you in automatically as `operator`. Save your results to a separate drive before shutting down.

## Included Tools

| Task | Tools |
| --- | --- |
| Review logs and timelines | [Trivium](https://github.com/sumeshi/trivium), [Quilt](https://github.com/sumeshi/quilt), VSCodium |
| Inspect disk images | The Sleuth Kit, libewf, [ntfsfind](https://github.com/sumeshi/ntfsfind), [ntfsdump](https://github.com/sumeshi/ntfsdump) |
| Analyze Windows artifacts | EvtxECmd, MFTECmd, RECmd, RLA, PECmd, AppCompatCacheParser, AmcacheParser, LECmd, JLECmd, RBCmd |
| Export Windows artifacts to JSON or Elasticsearch | [evtx2es](https://github.com/sumeshi/evtx2es), [mft2es](https://github.com/sumeshi/mft2es), [prefetch2es](https://github.com/sumeshi/prefetch2es), [reg2es](https://github.com/sumeshi/reg2es) and their `*2json` commands |
| Search text and inspect binaries | ripgrep, ripgrep-all, bstrings, ImHex, YARA-X |
| Identify files and inspect metadata | Magika, ExifTool, `file` |
| Query databases and structured data | DuckDB, SQLite, DB Browser for SQLite, jq, yq |
| Analyze memory images | Volatility 3 |
| Review packet captures | Wireshark, TShark |

## License

The Bureau source code is licensed under the [MIT License](LICENSE). The logo and bundled software have their own terms. See the [third-party notices](branding/licenses) and `/usr/share/licenses/` in the live session.
