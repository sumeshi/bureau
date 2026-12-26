status is-interactive; or return
set -g fish_greeting
set -gx EDITOR nvim
set -gx VISUAL nvim
abbr --add ll 'eza --long --group-directories-first'

# Yakuake uses Konsole's terminal component. Leave editor terminals alone.
if set -q KONSOLE_DBUS_SESSION; and not set -q TMUX; and isatty stdin; and test "$TERM_PROGRAM" != vscode
    exec tmux new-session
end
