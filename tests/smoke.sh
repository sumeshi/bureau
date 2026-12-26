#!/usr/bin/env bash
# Run on the staged profile. Do not let a missing binary fall back to the host.
set -euo pipefail
cd "$1"
declare -A file_permissions=()
source ./profiledef.sh
bin="$PWD/airootfs/usr/local/bin"
for script in airootfs/usr/local/share/bureau/*.sh; do
    bash -n "$script"
done

for command in evtx2es evtx2json mft2es mft2json prefetch2es prefetch2json reg2es reg2json ntfsfind ntfsdump qlt; do
    "$bin/$command" --help >/dev/null
    echo "$command OK"
done

record=$(echo '{"host":"operator","count":1}' |
    "$bin/qlt" load --stdin-format jsonl - select host - show --format jsonl)
[[ $record == '{"host":"operator"}' ]]
"$bin/yr" --version
"$bin/magika" --version
[[ $("$bin/magika" --format '%l' airootfs/usr/share/backgrounds/bureau.png) == png ]]
cmp airootfs/opt/bureau/magika/RUST-NOTICES.txt ../../branding/licenses/magika/RUST-NOTICES.txt
"$bin/imhex" --appimage-version
"$bin/trivium" --appimage-version
locales=(airootfs/opt/bureau/vscodium/locales/*.pak)
[[ ${#locales[@]} == 2 ]]
test -s airootfs/opt/bureau/vscodium/locales/en-US.pak
test -s airootfs/opt/bureau/vscodium/locales/en-GB.pak
"$bin/codium" --version

for executable in "$bin"/* airootfs/opt/bureau/vscodium/{codium,chrome_crashpad_handler}; do
    path=$(realpath -e -- "$executable")
    [[ $path == "$PWD/airootfs/opt/bureau/"* ]]
    [[ ${file_permissions[${path#"$PWD/airootfs"}]} == 0:0:755 ]]
done
extensions=airootfs/opt/bureau/vscodium/resources/app/extensions
test -s "$extensions/theme-defaults/themes/dark_modern.json"
for file in package.json bureau-color-theme.json; do
    cmp "$extensions/theme-bureau/$file" "../../branding/theme-bureau/$file"
done
cmp airootfs/opt/bureau/tools.lock.toml ../../manifests/tools.lock.toml
echo 'Profile smoke test passed'
