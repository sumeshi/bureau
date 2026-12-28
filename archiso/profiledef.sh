#!/usr/bin/env bash
# Sourced by mkarchiso from the staged profile directory.
iso_name="sipdep-bureau-xfce"
iso_label="SIPDEP_BUREAU"
iso_publisher="SIPDEP"
iso_application="SIPDEP Bureau"
iso_version="$(date -u -d "@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)"
install_dir="bureau"
bootmodes=('bios.syslinux' 'uefi.systemd-boot')
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
# The staged validation profile also uses lighter xz compression for the initramfs.
squashfs_level=17
if [[ -f airootfs/etc/mkinitcpio.conf.d/validation.conf ]]; then
    squashfs_level=3
fi
airootfs_image_tool_options=(
    '-comp' 'zstd' '-Xcompression-level' "${squashfs_level}" '-b' '1M'
    # Both boot loaders already have the kernel by the time the live root is packed.
    '-wildcards' '-e' 'usr/lib/modules/*/vmlinuz'
)

# archiso resets overlay modes. Include the editor's helper executables too.
file_permissions=()
while IFS= read -r -d '' executable; do
    file_permissions["${executable#airootfs}"]="0:0:755"
done < <(find airootfs/opt/bureau -type f -perm /111 -print0)
