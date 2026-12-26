#!/usr/bin/env bash
# Sourced by mkarchiso from the staged profile directory.
iso_name="sipdep-bureau-i3"
iso_label="SIPDEP_BUREAU"
iso_publisher="SIPDEP"
iso_application="SIPDEP Bureau"
iso_version="$(date -u -d "@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)"
install_dir="bureau"
bootmodes=('bios.syslinux' 'uefi.systemd-boot')
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '3' '-b' '1M')

# archiso resets overlay modes. Include the editor's helper executables too.
file_permissions=()
while IFS= read -r -d '' executable; do
    file_permissions["${executable#airootfs}"]="0:0:755"
done < <(find airootfs/opt/bureau -type f -perm /111 -print0)
