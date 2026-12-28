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
export SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)
shopt -s nullglob
keys=(keys/pgp/*.asc)
if (( ${#keys[@]} )); then
    gpg --batch --import "${keys[@]}"
fi
printf 'SRCEXT=.src.tar.gz\n' > "$HOME/.makepkg.conf"
# A full mirror of projects such as GCC can exceed GitHub's per-asset limit.
# Seed only explicitly pinned Git trees. Leave unpinned inputs to makepkg.
while read -r field equals spec; do
    [[ $field == source && $equals == = ]] || continue
    url=${spec#*::}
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
    if git -C "$mirror" -c fetch.unpackLimit=1 fetch --depth=1 --no-tags origin "$ref"; then
        git -C "$mirror" update-ref HEAD 'FETCH_HEAD^{commit}'
        if [[ $ref == refs/tags/* ]]; then git -C "$mirror" update-ref "$ref" FETCH_HEAD; fi
        git -C "$mirror" pack-refs --all
        mv "$mirror" "$local_name"
    fi
done < .SRCINFO
makepkg --allsource --holdver --noconfirm
test -f "$archive" && test ! -L "$archive" || exit 1
cat -- "$archive" >&3
