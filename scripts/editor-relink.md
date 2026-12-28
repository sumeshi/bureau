# Replacing the VSCodium libraries

Work on a private copy of the complete /opt/bureau/vscodium directory.
Keep an unmodified copy for comparison. For FFmpeg, extract the Electron
source tree, its patches, the Chromium checkout and the corresponding
FFmpeg sources listed in the download records. Follow Electron's Linux
build instructions for this revision, applying its patches and using
the same target architecture and codec configuration.

Build the modified ffmpeg target in that output directory with
`autoninja -C out/Release ffmpeg`. Replace libffmpeg.so alongside codium
in the private copy with the ABI-compatible output. Run that copy with
a fresh user data directory and check editor startup and media playback.
For statically linked changes, rebuild Electron and package the editor
using VSCodium's build scripts and the pinned Code OSS version.
