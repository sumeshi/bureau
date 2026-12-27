# SIPDEP Bureau

SIPDEP Bureau is an Arch Linux live ISO for forensic analysis and log review.
Use it in an x86_64 virtual machine to examine existing disk images, Windows artifacts and packet captures.

![SIPDEP Bureau desktop with the Xfce panel and application launcher](docs/desktop.png)

## Download

**[Download a development image from GitHub Actions](https://github.com/sumeshi/bureau/actions/workflows/iso.yml?query=branch%3Adevelop)**

Sign in to GitHub and open the latest successful **Build live ISO** run. Under **Artifacts**, download the ISO and `bureau-metadata` from the same run. Downloads are available for seven days.

<details>
<summary>Verify the ISO</summary>

Extract `bureau-metadata` into the directory containing the ISO. On Linux, run the following command from that directory.

```sh
sha256sum -c sipdep-bureau-xfce-*.iso.sha256
```

</details>

## Getting Started

1. Create a virtual machine with 2 vCPUs and at least 4 GiB of RAM. Use BIOS or UEFI with Secure Boot disabled.
2. Attach the ISO as a virtual DVD and boot from it. Bureau signs you in to Xfce as `operator`. The clock uses UTC.
3. Press **Super+D** to find an application, **Ctrl+I** to open the terminal or **Super+/** to view keyboard shortcuts. Super is the Windows or Command key.

> [!IMPORTANT]
> The live session is temporary. Save your results to a separate work disk before shutting down or restarting.

On VMware Workstation and Fusion, you can enable clipboard sharing and drag and drop in the VM's isolation settings.

## Review a Windows Event Log

Open a terminal in a writable directory containing a copy of `System.evtx`. Convert the log to JSON Lines with [evtx2json](https://github.com/sumeshi/evtx2es).

```sh
evtx2json System.evtx --format jsonl -o events.jsonl
```

Open [Trivium](https://github.com/sumeshi/trivium) from the bottom panel. Click **Choose files**, select `events.jsonl` and click **Import and open**. You can filter events, add notes and export selected rows to CSV.

For a quick preview in the terminal, print the timestamp, event ID and hostname of the first ten records.

```sh
head -n 10 events.jsonl | jq -r '[.["@timestamp"], .winlog.event_id, .winlog.computer_name] | @tsv'
```

## Included Tools

| Task | Tools |
| --- | --- |
| Review logs and timelines | [Trivium](https://github.com/sumeshi/trivium), VSCodium |
| Filter and query tabular data | [Quilt](https://github.com/sumeshi/quilt) (`qlt`), DuckDB, DB Browser for SQLite |
| Inspect disk images | The Sleuth Kit, libewf, [ntfsfind](https://github.com/sumeshi/ntfsfind), [ntfsdump](https://github.com/sumeshi/ntfsdump) |
| Convert Windows artifacts to JSON | [evtx2json](https://github.com/sumeshi/evtx2es), [mft2json](https://github.com/sumeshi/mft2es), [prefetch2json](https://github.com/sumeshi/prefetch2es), [reg2json](https://github.com/sumeshi/reg2es) |
| Inspect files and metadata | ImHex, ExifTool, Magika, YARA-X |
| Analyze memory images | Volatility 3 |
| Review packet captures | Wireshark, TShark |

### Eric Zimmerman's EZ Tools

| Artifact | Command |
| --- | --- |
| Event logs and NTFS records | `EvtxECmd`, `MFTECmd` |
| Registry hives and transaction logs | `RECmd`, `rla` |
| Prefetch, ShimCache and Amcache | `PECmd`, `AppCompatCacheParser`, `AmcacheParser` |
| Shortcuts, Jump Lists and Recycle Bin metadata | `LECmd`, `JLECmd`, `RBCmd` |
| ASCII and UTF-16LE strings | `bstrings` |

The [EZ Tools](https://ericzimmerman.github.io/) commands also work in lowercase, for example `evtxecmd --help`. Event maps, Registry plugins and batch files are available offline. External crash reporting is disabled for these tools.

## License

The Bureau source code is licensed under the [MIT License](LICENSE). The logo and bundled software have their own terms. See the [third-party notices](branding/licenses) and `/usr/share/licenses/` in the live session.
