#!/usr/bin/env bash
# Reuse the container's pacman cache on a transient mirror failure. Package
# authentication and every mkarchiso step still run under the original command.
set -euo pipefail
log=$(mktemp)
trap 'rm -f -- "$log"' EXIT

for attempt in 1 2 3; do
    if LC_MESSAGES=C "$@" 2>&1 | tee "$log"; then
        exit 0
    else
        status=$?
    fi
    if (( attempt == 3 )) ||
        ! grep -Eiq 'error: failed retrieving file .* (Operation too slow|Connection timed out|Timeout was reached|Could not resolve host|The requested URL returned error: (429|502|503|504))' "$log" ||
        grep -Eiq 'error: .*(invalid|corrupt|signature|checksum|unknown trust)' "$log"; then
        exit "$status"
    fi
    echo "Temporary pacman download failure. Retrying in $((attempt * 5)) seconds." >&2
    sleep "$((attempt * 5))"
done
