# Send only tmux IDs to the preview and switch commands. Names are display text.
switch $argv[1]
    case session
        set cmd list-sessions
        set fmt '#{session_id}: #{session_name} (#{session_windows} windows)'
    case window
        set cmd list-windows -a
        set fmt '#{session_id}:#{window_index} #{session_name}:#{window_index}  #{window_name}'
    case pane
        set cmd list-panes -a
        set fmt '#{pane_id} #{session_name}:#{window_index}.#{pane_index}  #{pane_current_command}  #{pane_current_path}'
    case '*'
        exit 2
end

set choice (tmux $cmd -F "$fmt" | fzf --no-multi --with-nth=2.. \
    --layout=reverse --prompt="$argv[1]> " --header='Enter to switch, Esc to cancel' \
    --preview='tmux capture-pane -p -t {1} -S -100' --preview-window='right,55%')
or exit 0
if test -n "$choice"
    tmux switch-client -t (string split -m1 ' ' -- "$choice")[1]
end
