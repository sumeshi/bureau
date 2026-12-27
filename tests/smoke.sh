#!/usr/bin/env bash
# Run on the staged profile. Do not let a missing binary fall back to the host.
set -euo pipefail
repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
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

# The installer runs --help. Check the launchers and aliases together in the staged profile.
ez=airootfs/opt/bureau/eztools
cmp airootfs/opt/bureau/eztools.lock.toml "$repo/manifests/eztools.lock.toml"
for name in EvtxECmd MFTECmd RECmd PECmd LECmd JLECmd RBCmd AmcacheParser bstrings rla AppCompatCacheParser; do
    app="$ez/$name/$name"
    [[ -x $app && -s $app.dll && -s $app.deps.json && -s $app.runtimeconfig.json ]]
    bash -n "$app"
    aliases=("$bin/$name")
    case "$name" in
        bstrings) ;;
        rla) aliases+=("$bin/RLA") ;;
        *) aliases+=("$bin/${name,,}") ;;
    esac
    for alias in "${aliases[@]}"; do
        [[ -L $alias && $(readlink "$alias") != /* && $alias -ef $app ]]
    done
    echo "$name OK"
done
if grep -Ei '"(Exceptionless|ServiceStack\.Text)(/|")' "$ez"/*/*.deps.json; then
    echo 'Unexpected EZ Tools dependency' >&2
    exit 1
fi
maps=("$ez"/EvtxECmd/Maps/*.map)
batches=("$ez"/RECmd/BatchExamples/*.reb)
plugins=("$ez"/RECmd/Plugins/RegistryPlugin.*.dll)
licenses=(airootfs/usr/share/licenses/eztools/*.LICENSE)
[[ ${#maps[@]} == 474 && ${#batches[@]} == 20 && ${#plugins[@]} == 12 && ${#licenses[@]} == 11 ]]
for file in "${maps[@]}" "${batches[@]}" "${plugins[@]}" "${licenses[@]}" airootfs/usr/share/licenses/eztools/{NOTICE,packages.tsv}; do
    test -s "$file"
done

record=$(echo '{"host":"operator","count":1}' |
    "$bin/qlt" load --stdin-format jsonl - select host - show --format jsonl)
[[ $record == '{"host":"operator"}' ]]
[[ $("$bin/langscan" --version) == "langscan 0.5.0" ]]
# Only the second line contains Japanese hiragana.
hits=$(LC_ALL=C.UTF-8 printf 'English\n\u3053\u3093\u306b\u3061\u306f\n' |
    "$bin/langscan" --lang ja --format json | tr -d '[:space:]')
[[ $hits == '[{"file":null,"hits":{"ja":[2]}}]' ]]
# A new binary or source archive requires a fresh review of the Rust notices.
(cd airootfs/opt/bureau/langscan && sha256sum --check --strict "$repo/branding/licenses/langscan/SHA256SUMS")
echo "langscan OK"
"$bin/yr" --version
"$bin/magika" --version
[[ $("$bin/magika" --format '%l' airootfs/usr/share/backgrounds/bureau.png) == png ]]
cmp airootfs/opt/bureau/magika/RUST-NOTICES.txt "$repo/branding/licenses/magika/RUST-NOTICES.txt"
test -x "$bin/imhex"
readelf -d "$bin/imhex" | grep -F 'libimhex.so.1.38.1'
test -s airootfs/usr/lib/libimhex.so.1.38.1
test -s airootfs/usr/lib/imhex/plugins/builtin.hexplug
test -s airootfs/usr/share/imhex/magic/portable_executable_magic
test ! -e airootfs/usr/share/imhex/patterns/ffx
test ! -e airootfs/usr/share/imhex/patterns/bastion
test ! -e airootfs/opt/bureau/imhex/usr/bin/imhex-updater
"$bin/trivium" --appimage-version 2>&1 | grep -F 'https://github.com/AppImage/type2-runtime/commit/fedfad5'
locales=(airootfs/opt/bureau/vscodium/locales/*.pak)
[[ ${#locales[@]} == 2 ]]
test -s airootfs/opt/bureau/vscodium/locales/en-US.pak
test -s airootfs/opt/bureau/vscodium/locales/en-GB.pak
grep -Fq 'Copyright (c) Electron contributors' airootfs/opt/bureau/vscodium/LICENSE.electron
test -s airootfs/opt/bureau/vscodium/LICENSES.chromium.html
test -s airootfs/opt/bureau/vscodium/LICENSE.code-oss
test -s airootfs/opt/bureau/vscodium/ThirdPartyNotices.code-oss-cli.txt
"$bin/codium" --version

for executable in "$bin"/* airootfs/opt/bureau/vscodium/{codium,chrome_crashpad_handler}; do
    path=$(realpath -e -- "$executable")
    [[ $path == "$PWD/airootfs/opt/bureau/"* ]]
    [[ ${file_permissions[${path#"$PWD/airootfs"}]} == 0:0:755 ]]
done
extensions=airootfs/opt/bureau/vscodium/resources/app/extensions
test -s "$extensions/theme-defaults/themes/dark_modern.json"
for file in package.json bureau-color-theme.json; do
    cmp "$extensions/theme-bureau/$file" "$repo/branding/theme-bureau/$file"
done
cmp airootfs/opt/bureau/tools.lock.toml "$repo/manifests/tools.lock.toml"
echo 'Profile smoke test passed'
