"""Exercise actual retrieval and discard all inputs on the read-only validation runner."""

from pathlib import Path
import tempfile
import tomllib

from . import prepare_release, source_plan
from . import redistribution as audit


def check(folder):
    policy = tomllib.loads((audit.MANIFESTS / "redistribution.toml").read_text())
    tools = tomllib.loads((audit.MANIFESTS / audit.TOOLS).read_text())
    plan = source_plan.origins(policy, tools)
    notices = {p for p, (method, _) in plan.items() if method == "notice"}
    packages = {Path(p).parent.name for p in notices} | {"base", "eza"}
    scope = {p: data for p, data in plan.items() if p in notices or (
        data[0] == "arch" and Path(p).name.rsplit("-", 2)[0] in packages)}
    pins = policy["materials"]
    prepare_release.restore(folder, scope, pins)
    missing = [p for p in scope if not (folder / p).is_file()]
    if missing:
        raise SystemExit(f"Could not restore {missing}")
    if any(audit.digest(folder / p) != pins[p] for p in notices):
        raise SystemExit("Notice mismatch")
    print(f"Recovered and verified {len(notices)} notices from package sources. Discarding all inputs.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
