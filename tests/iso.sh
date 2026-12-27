#!/usr/bin/env bash
# Inspect the finished image without mounting it or running guest code.
set -euo pipefail

if [[ ! -f ${1:-} ]]; then
    echo 'Usage: make check-iso ISO=path/to/image.iso' >&2
    exit 2
fi

size=$(stat -c %s -- "$1")
echo "ISO size: $size bytes"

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
grep -Fq 'cow_spacesize=1G' "$work/bios"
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
check_file opt/bureau/eztools.lock.toml manifests/eztools.lock.toml
check_file usr/share/licenses/eztools/NOTICE branding/licenses/eztools/NOTICE
# Match the entire published payload against the profile that passed the smoke test.
profile=build/profile/airootfs
unsquashfs -no-progress -d "$work/image" "$work/airootfs.sfs" opt/bureau/eztools usr/share/licenses/eztools usr/local/bin
# Allow the exit trap to remove the extracted tree when the image root is read-only.
chmod u+w "$work/image"
for tree in opt/bureau/eztools usr/share/licenses/eztools; do
    diff -qr --no-dereference "$profile/$tree" "$work/image/$tree"
done
unsquashfs -lln "$work/airootfs.sfs" opt/bureau/eztools >"$work/eztools"
apps=("$work/image"/opt/bureau/eztools/*)
[[ ${#apps[@]} == 11 ]]
for directory in "${apps[@]}"; do
    name=${directory##*/}
    app="opt/bureau/eztools/$name/$name"
    grep -Eq "^-rwxr-xr-x +0/0 +.*/$app$" "$work/eztools"
    test -s "$directory/$name.dll"
done
for link in "$profile"/usr/local/bin/*; do
    [[ -L $link ]] || continue
    target=$(readlink "$link")
    [[ $target == */opt/bureau/eztools/* ]] || continue
    [[ $(readlink "$work/image/usr/local/bin/${link##*/}") == "$target" ]]
done
# Check both commands in each converter bundle, langscan and the desktop AppImage.
for name in {evtx,mft,prefetch,reg}2{es,json} ntfsfind ntfsdump langscan trivium imhex; do
    link="usr/local/bin/$name"
    [[ $(readlink "$work/image/$link") == "$(readlink "$profile/$link")" ]]
    binary=$(realpath -e --relative-to="$profile" "$profile/$link")
    check_file "$binary" "$profile/$binary"
done
for file in lib/libimhex.so.1.38.1 lib/imhex/plugins/builtin.hexplug; do
    check_file "opt/bureau/imhex/usr/$file" "$profile/opt/bureau/imhex/usr/$file"
done
for file in LICENSE RUST-NOTICES.txt COPYRIGHT-library.html.gz SHA256SUMS langscan-0.5.0-Sources.tar.gz; do
    check_file "opt/bureau/langscan/$file" "$profile/opt/bureau/langscan/$file"
done
for file in LICENSE LICENSE.electron LICENSES.chromium.html LICENSE.code-oss ThirdPartyNotices.code-oss-cli.txt; do
    check_file "opt/bureau/vscodium/$file" "$profile/opt/bureau/vscodium/$file"
done
for path in opt/bureau/vscodium/locales/{en-US,en-GB}.pak \
    usr/share/fonts/noto/NotoSans-Regular.ttf usr/share/fonts/TTF/HackNerdFontMono-Regular.ttf; do
    unsquashfs -cat "$work/airootfs.sfs" "$path" >"$work/resource"
    test -s "$work/resource"
done
check_file usr/share/backgrounds/bureau.png branding/wallpaper.png
for path in usr/share/icons/hicolor/scalable/apps/sipdep-bureau-logo.svg etc/xdg/fastfetch/bureau.txt; do
    check_file "$path" "build/profile/airootfs/$path"
done
# mkarchiso appends the live image identity to our distribution metadata.
unsquashfs -cat "$work/airootfs.sfs" etc/os-release >"$work/os-release"
grep -Fxq 'IMAGE_ID=sipdep-bureau-xfce' "$work/os-release"
grep -Eq '^IMAGE_VERSION=.+$' "$work/os-release"
sed '/^IMAGE_ID=/d; /^IMAGE_VERSION=/d' "$work/os-release" | cmp archiso/airootfs/etc/os-release -
for unit in vmtoolsd vmware-vmblock-fuse; do
    unsquashfs -cat "$work/airootfs.sfs" "usr/lib/systemd/system/$unit.service" >"$work/$unit"
    grep -Fxq 'ConditionVirtualization=vmware' "$work/$unit"
done
unsquashfs -cat "$work/airootfs.sfs" etc/xdg/autostart/vmware-user.desktop >"$work/vmware-user"
grep -Fxq 'Exec=/usr/bin/vmware-user-suid-wrapper' "$work/vmware-user"
unsquashfs -lln "$work/airootfs.sfs" usr/bin/vmware-user-suid-wrapper >"$work/wrapper"
grep -Eq '^-rws[^ ]* +0/0 +.*usr/bin/vmware-user-suid-wrapper$' "$work/wrapper"
for file in package.json bureau-color-theme.json; do
    check_file "opt/bureau/vscodium/resources/app/extensions/theme-bureau/$file" "branding/theme-bureau/$file"
done
for path in \
    etc/tmpfiles.d/bureau.conf usr/local/share/bureau/vscodium/settings.json \
    etc/locale.conf etc/sysusers.d/bureau.conf etc/lightdm/lightdm.conf.d/10-bureau.conf \
    etc/mkinitcpio.conf.d/archiso.conf \
    etc/bureau/{gtk.css,rofi.rasi,launcher.rasi,dunstrc,sqlitebrowser.conf,trivium-theme.json} \
    etc/xprofile etc/bureau/mimeapps.list etc/gtk-3.0/settings.ini \
    etc/bureau/lsb-release etc/xdg/fastfetch/config.jsonc \
    etc/systemd/system/vmware-vmblock-fuse.service.d/desktop.conf \
    usr/local/share/bureau/{shortcuts,wallpaper}.sh \
    etc/fish/conf.d/bureau.fish etc/tmux.conf usr/local/share/bureau/pick.fish \
    usr/share/licenses/bureau-icons/{LICENSE,NOTICE} \
    usr/share/icons/Bureau/scalable/apps/{bureau-menu,user-home,org.xfce.thunar,trivium,codium,org.xfce.terminal,nvim,chromium,imhex}.svg; do
    check_file "$path" "archiso/airootfs/$path"
done
while read -r file; do
    check_file "${file#archiso/airootfs/}" "$file"
done < <(find archiso/airootfs/etc/bureau/xfce4 archiso/airootfs/usr/local/share/applications \
    archiso/airootfs/usr/share/licenses/bureau -type f)
check_file opt/bureau/magika/RUST-NOTICES.txt branding/licenses/magika/RUST-NOTICES.txt

unsquashfs -ls "$work/airootfs.sfs" > "$work/files"
# The tmpfiles rule may also run during package installation.
if grep -Fxq 'squashfs-root/etc/lsb-release' "$work/files"; then
    check_file etc/lsb-release archiso/airootfs/etc/bureau/lsb-release
fi
for path in usr/bin/{xfwm4,xfce4-popup-applicationsmenu,xfce4-terminal,chromium,wireshark,tshark,sqlitebrowser,duckdb,vol,docker} \
    usr/bin/{mmls,fls,ewfinfo,ewfmount,ewfexport,ewfverify,vendor_perl/exiftool} \
    usr/bin/{fastfetch,lsb_release,xfce4-session-logout,vmtoolsd,vmware-vmblock-fuse,vmware-user-suid-wrapper} \
    usr/bin/dotnet usr/share/dotnet/dotnet usr/share/licenses/eztools/packages.tsv \
    opt/bureau/eztools/EvtxECmd/Maps/Security_Microsoft-Windows-Security-Auditing_4624.map \
    opt/bureau/eztools/RECmd/{BatchExamples/BasicSystemInfo.reb,Plugins/RegistryPlugin.MountedDevices.dll} \
    usr/lib/open-vm-tools/plugins/vmusr/{libdndcp,libresolutionSet}.so \
    etc/systemd/system/multi-user.target.wants/{vmtoolsd,vmware-vmblock-fuse}.service \
    usr/share/icons/Bureau/scalable/apps/xfsm-{logout,reboot,shutdown,suspend,hibernate,switch-user}.svg \
    usr/share/xsessions/xfce.desktop usr/lib/chromium/locales/en-US.pak \
    etc/xdg/menus/xfce-applications.menu usr/share/xfce4/helpers/chromium.desktop \
    usr/share/applications/{thunar,thunar-bulk-rename,xfce-settings-manager,chromium,org.wireshark.Wireshark,sqlitebrowser,org.neovim.nvim}.desktop \
    usr/share/icons/Bureau/scalable/apps/{folder,folder-open}.svg \
    usr/share/themes/Bureau/xfwm4/{themerc,close-active.xpm,hide-active.xpm,maximize-active.xpm} \
    usr/share/licenses/volatility3/LICENSE.txt usr/local/bin/{imhex,magika,yr}; do
    grep -Fxq "squashfs-root/$path" "$work/files" || { echo "Missing $path" >&2; exit 1; }
done
if grep -E -e '/usr/bin/(i3|polybar|qv4l2|qvidcap)$|/usr/bin/ewfacquire' \
    -e '/usr/share/applications/(xfce4-mail-reader|qv4l2|qvidcap)\.desktop$' \
    -e '/usr/local/share/bureau/power\.sh$' "$work/files"; then
    echo 'Found excluded utilities' >&2
    exit 1
fi
unsquashfs -cat "$work/airootfs.sfs" usr/share/licenses/superfile/LICENSE >"$work/superfile"
grep -Fq 'MIT License' "$work/superfile"
unsquashfs -cat "$work/airootfs.sfs" usr/share/licenses/ttf-hack-nerd/LICENSE.md >"$work/hack"
grep -Fq 'Bitstream Vera License' "$work/hack"
echo 'ISO checks passed'
