#!/bin/bash
# Stdout is reserved for the completed archive. No host mounts or credentials.
set -euo pipefail
exec 3>&1 >&2
repository=$1
tag=$2
archive=$3
git clone -q --depth 1 --single-branch --branch "$tag" "$repository" packaging
cd packaging
test "$(git rev-parse HEAD)" = "$(git rev-parse "refs/tags/$tag^{commit}")"
SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)
export SOURCE_DATE_EPOCH
shopt -s nullglob
keys=(keys/pgp/*.asc)
if (( ${#keys[@]} )); then
    gpg --batch --import "${keys[@]}"
fi
printf 'SRCEXT=.src.tar.gz\n' > "$HOME/.makepkg.conf"
# A full mirror of projects such as GCC can exceed GitHub's per-asset limit.
# Seed only explicitly pinned Git trees. Leave unpinned inputs to makepkg.
gnu_parent=
while read -r field equals spec; do
    [[ $field == source && $equals == = ]] || continue
    url=${spec#*::}
    # Seed only known release files. makepkg still enforces the recipe's
    # checksums and signatures and uses its own URL if the mirrors are down.
    mirrors=()
    case $url in
        https://gmplib.org/download/gmp/gmp-6.3.0.tar.lz|https://gmplib.org/download/gmp/gmp-6.3.0.tar.lz.sig)
            # gmplib.org intermittently times out on hosted runners.
            mirrors=(https://ftp.gnu.org/gnu/gmp)
            ;;
        https://gitlab.freedesktop.org/xdg/shared-mime-info/-/archive/2.5.1/shared-mime-info-2.5.1.tar.bz2)
            # GitLab sometimes returns gzip at this bzip2 URL.
            mirrors=(https://distfiles.gentoo.org/distfiles/2f https://distfiles.macports.org/shared-mime-info)
            ;;
    esac
    if (( ${#mirrors[@]} )); then
        file=${url##*/}
        for base in "${mirrors[@]}"; do
            if curl -qfsSL --proto '=https' --connect-timeout 15 --max-time 120 --retry 2 --remove-on-error \
                    "$base/$file" -o "$file.part"; then
                mv "$file.part" "$file"
                break
            fi
        done
        continue
    fi
    # The GNU recipes name submodule repositories without a ref. Resolve each
    # gitlink from the pinned parent so we fetch the exact tree used in the build.
    if [[ -n $gnu_parent ]]; then
        case $url in
            git+https://git.savannah.gnu.org/git/gnulib.git) module=gnulib;;
            git+https://git.savannah.gnu.org/git/paxutils.git) module=paxutils;;
            git+https://github.com/gnulib-modules/bootstrap.git) module=gl-mod/bootstrap;;
            *) module=;;
        esac
        if [[ -n $module ]]; then
            oid=$(git -C "$gnu_parent" ls-tree HEAD -- "$module" |
                awk '$1 == "160000" && $2 == "commit" {print $3}')
            [[ $oid =~ ^[0-9a-f]{40}$ ]] || exit 1
            url+="#commit=$oid"
        fi
    fi
    [[ $url == git+https://*#* ]] || continue
    fragment=${url#*#}
    fragment=${fragment%%\?*}
    url=${url#git+}
    url=${url%%[?#]*}
    local_name=${url##*/}
    local_name=${local_name%.git}
    if [[ $spec == *::* ]]; then local_name=${spec%%::*}; fi
    [[ $local_name =~ ^[A-Za-z0-9_+.-]+$ && ! -e $local_name ]] || continue
    case $fragment in
        tag=*) ref="refs/tags/${fragment#tag=}";;
        commit=*) ref=${fragment#commit=};;
        *) continue;;
    esac
    mirror=$(mktemp -d)
    git init -q --bare "$mirror"
    git -C "$mirror" remote add origin "$url"
    # These mirrors carry the same pinned commits or signed upstream tags.
    fetch=(--depth=1 --no-tags)
    remote=origin
    case "$url#$ref" in
        https://git.0pointer.net/clone/libcanberra.git#c0620e432650e81062c1967cc669829dbd29b310)
            remote=https://github.com/sailfishos-mirror/libcanberra.git
            fetch=(--depth=3 --tags)  # Preserve v0.30 for the recipe's git describe.
            ;;
        https://git.gnu.org.ua/gdbm.git#refs/tags/v1.26)
            remote=https://github.com/sailfishos-mirror/gdbm.git
            ;;
        https://git.savannah.gnu.org/git/gnulib.git#*)
            remote=https://github.com/coreutils/gnulib.git
            ;;
        https://git.savannah.gnu.org/git/paxutils.git#*)
            remote=https://github.com/GitMirroring/paxutils.git
            ;;
        https://git.savannah.gnu.org/git/libtool.git#309bb53a8adfb22c6e5869cc8da049bf123e5438)
            remote=https://github.com/GitMirroring/libtool.git
            fetch=(--depth=1 --tags)
            ;;
        https://git.savannah.gnu.org/git/*.git#refs/tags/*|https://git.savannah.nongnu.org/git/*.git#refs/tags/*)
            if [[ $spec == *'?signed'* && $local_name =~ ^(acl|attr|coreutils|diffutils|findutils|gzip|tar)$ ]]; then
                remote="https://github.com/GitMirroring/$local_name.git"
            fi
            ;;
    esac
    if [[ $remote != origin ]]; then
        git -C "$mirror" remote add alternate "$remote"
        remote=alternate
    fi
    if git -C "$mirror" -c fetch.unpackLimit=1 fetch "${fetch[@]}" "$remote" "$ref"; then
        git -C "$mirror" update-ref HEAD 'FETCH_HEAD^{commit}'
        if [[ $ref == refs/tags/* ]]; then
            git -C "$mirror" update-ref "$ref" FETCH_HEAD
        else
            [[ $(git -C "$mirror" rev-parse HEAD) == "$ref" ]] || exit 1
        fi
        if [[ $url == https://git.savannah.gnu.org/git/* && -z $gnu_parent ]]; then
            gnu_parent=$local_name
        fi
        git -C "$mirror" pack-refs --all
        mv "$mirror" "$local_name"
    fi
done < .SRCINFO
# Some bundled certificates predate the signing subkey. Refresh only on a
# missing key, using the primary fingerprints explicitly allowed by this recipe.
log=$(mktemp)
if ! LC_ALL=C.UTF-8 makepkg --allsource --holdver --noconfirm 2>&1 | tee "$log"; then
    grep -qF 'unknown public key' "$log" || exit 1
    while read -r field equals fingerprint; do
        [[ $field == validpgpkeys && $equals == = && $fingerprint =~ ^[A-F0-9]{40}$ ]] || continue
        key=$(mktemp)
        curl -qfsSL --proto '=https' --retry 2 --max-time 30 --max-filesize 5242880 \
            "https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x$fingerprint" -o "$key" || continue
        primary=$(gpg --batch --with-colons --show-keys "$key" |
            awk -F: '$1 == "pub" {want=1} want && $1 == "fpr" {print $10; want=0}')
        [[ $primary == "$fingerprint" ]] || exit 1
        gpg --batch --import "$key"
        mkdir -p keys/pgp
        gpg --batch --armor --export "$fingerprint" > "keys/pgp/$fingerprint.asc"
    done < .SRCINFO
    makepkg --allsource --holdver --noconfirm
fi
test -f "$archive" && test ! -L "$archive" || exit 1
cat -- "$archive" >&3
