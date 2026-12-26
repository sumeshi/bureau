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
Super + B             Open Chromium
Alt + Tab             Cycle through windows
Super + Tab           Find an open window
Alt + F4              Close the active window
Super + Left / Right  Place a window on half the screen
Super + Up            Maximize or restore a window
Super + Down          Minimize a window
Super + F             Toggle fullscreen
Super + 1-4           Change workspace
Super + Shift + 1-4   Send a window to a workspace
Super + Shift + E     Reboot or power off
Ctrl + B, then ?      Show tmux shortcuts
Ctrl + R              Search Fish history
KEYS
