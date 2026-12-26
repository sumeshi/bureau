#!/usr/bin/env bash
# Bind the button to the displayed window, even if focus changes before the click.
stdbuf -oL xprop -root -spy _NET_ACTIVE_WINDOW | while read -r event; do
    id=${event##* }
    if [[ $id =~ ^0x[[:xdigit:]]+$ ]] && (( id != 0 )) &&
        class=$(xprop -id "$id" WM_CLASS 2>/dev/null) &&
        [[ ${class,,} != *'"codium"'* && ${class,,} != *'"vscodium"'* ]]; then
        printf "%%{A1:i3-msg '[id=%d] kill':}  ×  %%{A}\n" "$id"
    else
        echo
    fi
done
