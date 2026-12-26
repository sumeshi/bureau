#!/usr/bin/env bash
# The list is a searchable reference. Selecting a row never runs a command.
rofi -config /etc/bureau/rofi.rasi -dmenu -no-show-icons -no-custom -i \
    -p 'Shortcuts' -kb-cancel 'Escape,Super+slash' \
    -mesg 'Super is the Windows or Command key. Press Esc to close.' \
    -theme-str '
        window { width: 590px; }
        listview { lines: 12; spacing: 1px; }
        element { padding: 5px 9px; }
        element-text { font: "Hack Nerd Font Mono 10"; }
        textbox { padding: 6px; text-color: #8ACED6; }
    ' >/dev/null <<'KEYS'
F12 or Super + `      Show or hide the terminal overlay
Super + /             Show or hide this guide
Super + D             Find an application
Super + Enter         Open a new terminal
Super + E             Browse files in Thunar
Super + C             Open VSCodium
Super + Tab           Switch windows
Super + Shift + Q     Close the active window
Super + Shift + Space Float a window or tile it again
Super + F             Toggle fullscreen
Super + 1-9           Change workspace
Super + Shift + 1-9   Send a window to a workspace
Super + H/J/K/L       Focus left, down, up or right
Add Shift to H/J/K/L  Move the focused window
Super + Space         Focus the floating or tiled layer
Super + drag          Move or resize a floating window
Super + R             Resize with H/J/K/L, then Esc
Super + B / V         Split horizontally or vertically
Super + W / T         Use tabs or return to a split
Super + Shift + E     Reboot or power off
Ctrl + B, then ?      Show tmux shortcuts
Ctrl + R              Search Fish history
KEYS
