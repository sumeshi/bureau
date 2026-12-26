#!/usr/bin/env bash
# Keep one shell even when F12 is pressed repeatedly during startup.
if i3-msg -q '[instance="^bureau-drop$"] scratchpad show' 2>/dev/null; then
    i3-msg -q '[instance="^bureau-drop$" workspace="__focused__"] resize set 92 ppt 38 ppt, move position 4 ppt 7 ppt' 2>/dev/null
else
    exec flock --nonblock "$XDG_RUNTIME_DIR/bureau-drop.lock" \
        alacritty --class Alacritty,bureau-drop --title Terminal \
        -e tmux new-session -A -s scratch
fi
