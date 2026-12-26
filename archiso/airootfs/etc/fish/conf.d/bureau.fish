status is-interactive; or return

# Enter tmux once, only in the drop-down terminal.
if set -q KONSOLE_DBUS_SESSION; and not set -q TMUX; and isatty stdin; and test "$TERM_PROGRAM" != vscode
    exec tmux new-session
end

set -g fish_greeting
set -gx EDITOR nvim
set -gx VISUAL nvim
abbr --add ll 'eza --long --group-directories-first'
abbr --add la 'eza --long --all --group-directories-first'
abbr --add llt 'eza --long --tree'
abbr --add llg 'eza --long --git'

# Use the packaged integrations with no first-run downloads.
zoxide init fish | source
fzf_key_bindings

# This only applies when the user selects Fish's vi bindings.
bind -M insert -m default jj force-repaint
