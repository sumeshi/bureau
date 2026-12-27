#!/usr/bin/env bash
choice=$(printf '%s\n' Cancel Reboot 'Power off' |
    rofi -theme /etc/bureau/launcher.rasi -dmenu -no-custom -no-show-icons -p Session) || exit 0
case "$choice" in
    Reboot) systemctl reboot ;;
    'Power off') systemctl poweroff ;;
esac
