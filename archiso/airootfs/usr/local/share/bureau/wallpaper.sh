#!/usr/bin/env bash
# An i3 restart closes the output subscription. Keep only one watcher on reload.
exec 9>"$XDG_RUNTIME_DIR/bureau-wallpaper.lock"
flock -w 1 9 || exit 0

# Recenter the logo when the VM display changes resolution.
paint() {
    feh --no-fehbg --image-bg '#0c111b' --bg-max /usr/share/backgrounds/bureau.png
}
paint
i3-msg -m -t subscribe '["output"]' | while read -r _; do
    paint
done
