"""Private compression, unchanged release settings and transient package downloads."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts.profile import tools


class BuildTests(unittest.TestCase):
    def test_fast_profile_changes_only_compression_levels(self):
        with tempfile.TemporaryDirectory() as tmp:
            for fast, level, xz in [(True, "3", "-1"), (False, "17", "-6")]:
                profile = Path(tmp) / level
                tools.copy_profile(profile, fast=fast)
                settings = subprocess.check_output(["bash", "-euc", """
                    declare -A file_permissions=()
                    source profiledef.sh
                    for file in airootfs/etc/mkinitcpio.conf.d/*.conf; do source "$file"; done
                    echo "${airootfs_image_tool_options[*]}" "$COMPRESSION" "${COMPRESSION_OPTIONS[*]}"
                """], cwd=profile, text=True)
                self.assertEqual(settings.strip(), f"-comp zstd -Xcompression-level {level} -b 1M "
                                 f"-wildcards -e usr/lib/modules/*/vmlinuz xz -T1 {xz}")
                self.assertEqual((profile / "airootfs/etc/mkinitcpio.conf.d/validation.conf").exists(), fast)

    def test_package_download_retries_are_bounded_and_stop_on_authentication_errors(self):
        wrapper = tools.ROOT / "scripts/profile/retry-downloads.sh"
        transient = "error: failed retrieving file 'x' from mirror : Operation too slow."
        with tempfile.TemporaryDirectory() as tmp:
            delay = Path(tmp) / "sleep"
            delay.write_text("#!/bin/bash\nexit 0\n")
            delay.chmod(0o755)
            for msg, attempts, result in [(transient, 3, 4), ("error: invalid signature", 1, 4),
                                          (transient + "\nerror: corrupted package", 1, 4),
                                          ("error: failed retrieving file x : 404", 1, 4),
                                          (transient, 2, 0)]:
                with self.subTest(msg=msg, result=result):
                    command = """
                        echo attempt >> tries
                        if [[ $2 == 0 && $(wc -l < tries) == 2 ]]; then exit 0; fi
                        echo "$1" >&2
                        exit 4
                    """
                    count = Path(tmp) / "tries"
                    count.write_text("")
                    run = subprocess.run(["bash", wrapper, "bash", "-c", command, "_", msg, str(result)],
                                         cwd=tmp, capture_output=True, text=True,
                                         env={**os.environ, "PATH": tmp + ":" + os.environ["PATH"]})
                    self.assertEqual(run.returncode, result, run.stderr)
                    self.assertEqual(len(count.read_text().splitlines()), attempts)
