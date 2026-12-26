#!/usr/bin/env bash
# Inspect the finished image without mounting it or running guest code.
set -euo pipefail

if [[ ! -f ${1:-} ]]; then
    echo 'Usage: make check-iso ISO=path/to/image.iso' >&2
    exit 2
fi

# Apply the decimal 1 GB limit to the entire download, including both boot paths.
size=$(stat -c %s -- "$1")
echo "ISO size: $size bytes"
if (( size > 1000000000 )); then
    echo "ISO exceeds the 1 GB limit (1,000,000,000 bytes)" >&2
    exit 1
fi

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
xorriso -osirrox on -indev "$1" -report_el_torito plain \
    -extract /bureau/x86_64/airootfs.sfs "$work/airootfs.sfs" \
    -extract /bureau/x86_64/airootfs.sha512 "$work/airootfs.sha512" \
    -extract /boot/syslinux/syslinux.cfg "$work/bios" \
    -extract /loader/entries/bureau.conf "$work/uefi" \
    -extract /bureau/pkglist.x86_64.txt "$work/packages" \
    -extract /bureau/boot/x86_64/vmlinuz-linux "$work/kernel" \
    -extract /bureau/boot/x86_64/initramfs-linux.img "$work/initrd" >"$work/boot"

for firmware in BIOS UEFI; do
    grep -E "^El Torito boot img .* $firmware +y " "$work/boot"
done
[[ -s $work/kernel && -s $work/initrd ]]
bios=$(sed -n 's/^APPEND //p' "$work/bios")
uefi=$(sed -n 's/^options //p' "$work/uefi")
[[ -n $bios && $bios == "$uefi" && $bios != *%* ]]
grep -Fq 'systemd.default_timeout_start_sec=5min' "$work/bios"
(cd "$work" && sha512sum -c airootfs.sha512)

cut -d " " -f1 "$work/packages" >"$work/names"
while read -r package _; do
    [[ -z $package || $package == '#'* ]] && continue
    grep -Fxq "$package" "$work/names" || { echo "Missing package $package" >&2; exit 1; }
done < archiso/packages.x86_64

check_file() {
    unsquashfs -cat "$work/airootfs.sfs" "$1" | cmp "$2" -
}

check_file opt/bureau/tools.lock.toml manifests/tools.lock.toml
for path in opt/bureau/vscodium/locales/{en-US,en-GB}.pak \
    usr/share/fonts/noto/NotoSans-Regular.ttf usr/share/fonts/TTF/HackNerdFontMono-Regular.ttf; do
    unsquashfs -cat "$work/airootfs.sfs" "$path" >"$work/resource"
    test -s "$work/resource"
done
check_file usr/share/backgrounds/bureau.png branding/wallpaper.png
for file in package.json bureau-color-theme.json; do
    check_file "opt/bureau/vscodium/resources/app/extensions/theme-bureau/$file" "branding/theme-bureau/$file"
done
for path in \
    etc/tmpfiles.d/bureau.conf usr/local/share/bureau/vscodium/settings.json \
    etc/locale.conf etc/sysusers.d/bureau.conf etc/lightdm/lightdm.conf.d/10-bureau.conf \
    etc/mkinitcpio.conf.d/archiso.conf \
    etc/bureau/{i3.conf,polybar.ini,rofi.rasi,launcher.rasi,dunstrc} \
    etc/alacritty/alacritty.toml etc/gtk-3.0/settings.ini \
    usr/local/share/bureau/{close,dropdown,power,shortcuts,wallpaper}.sh \
    etc/fish/conf.d/bureau.fish etc/tmux.conf usr/local/share/bureau/pick.fish \
    usr/share/licenses/bureau-icons/{LICENSE,NOTICE} \
    usr/share/icons/Bureau/scalable/apps/{bureau-menu,org.xfce.thunar,trivium,codium,Alacritty,nvim}.svg; do
    check_file "$path" "archiso/airootfs/$path"
done
unsquashfs -cat "$work/airootfs.sfs" usr/share/licenses/superfile/LICENSE >"$work/superfile"
grep -Fq 'MIT License' "$work/superfile"
unsquashfs -cat "$work/airootfs.sfs" usr/share/licenses/ttf-hack-nerd/LICENSE.md >"$work/hack"
grep -Fq 'Bitstream Vera License' "$work/hack"
echo 'ISO checks passed'
