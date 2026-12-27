#!/usr/bin/env bash
# Xfdesktop identifies screens by their virtual display connector.
while read -r output; do
    base="/backdrop/screen0/monitor$output/workspace0"
    xfconf-query -c xfce4-desktop -p "$base/last-image" >/dev/null 2>&1 && continue
    xfconf-query -c xfce4-desktop -p "$base/last-image" -n -t string -s /usr/share/backgrounds/bureau.png
    # Zoom to fill non-16:9 displays without stretching the wordmark.
    xfconf-query -c xfce4-desktop -p "$base/image-style" -n -t int -s 5
    xfconf-query -c xfce4-desktop -p "$base/color-style" -n -t int -s 0
    xfconf-query -c xfce4-desktop -p "$base/rgba1" -n \
        -t double -s 0.047059 -t double -s 0.066667 -t double -s 0.105882 -t double -s 1
done < <(xrandr --query | awk '$2 == "connected" { print $1 }')
