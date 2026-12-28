"""Offline checks for draft-only source recovery and proposed material pins."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import subprocess
import tempfile
from threading import Barrier, get_ident
import tomllib
import unittest
from unittest.mock import patch

from scripts.sources import arch_sources, assemble_materials, desktop_sources, source_files, ubuntu_sources
from scripts.sources import check_collection, recovery, source_plan
from scripts.sources import collect_inputs as inputs
from scripts.release import prepare_release as prepare
from scripts.release import redistribution as audit


class Collection(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_partitions_cover_every_arch_source_once_and_all_materials(self):
        policy = tomllib.loads((audit.MANIFESTS / "redistribution.toml").read_text())
        tools = tomllib.loads((audit.MANIFESTS / audit.TOOLS).read_text())
        plan = source_plan.origins(policy, tools)
        paths = [name for i in range(1, 11) for name in check_collection.select(plan, policy, shard=(i, 10))]
        self.assertCountEqual(paths, [name for name, (method, _) in plan.items() if method == "arch"])
        with self.assertRaises(ValueError):
            check_collection.select(plan, policy, shard=(0, 10))
        full = check_collection.select(plan, policy, full=True)
        for path, (method, _) in plan.items():
            if method in ("notice", "assemble", "fetch", "retain"):
                self.assertIn(path, full)
        for review in policy["review"].values():
            sources = review.get("sources", {})
            if "materials/arch/cargo-sources.tar.gz" in sources:
                self.assertLessEqual(sources.keys(), full.keys())

    def test_material_zip_check_rejects_changed_bytes(self):
        path = "materials/NOTICE.txt"
        (self.root / "materials").mkdir()
        (self.root / path).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Unexpected ZIP content"):
            check_collection.check_bundles(self.root, {path: "0" * 64})

    def test_parallel_sources_are_verified_before_credits_and_checkpointed_serially(self):
        cli = "materials/tools/cli-sources.tar"
        desktop = "materials/tools/desktop-cargo.tar"
        credit = "materials/notices/cli-credits.txt"
        plan = dict.fromkeys((credit, cli, desktop), ("assemble", "test"))
        barrier = Barrier(2, timeout=5)
        checkpoints = []

        def build(name, target, *args):
            if name.endswith("-credits.txt"):
                for source in (cli, desktop):
                    self.assertTrue((self.root / source).is_file())
                target.write_bytes(b"license")
            else:
                barrier.wait()
                with target.open("wb") as stream:
                    stream.truncate(100 * 1024**2)

        def checkpoint():
            checkpoints.append(get_ident())
            self.assertFalse((self.root / credit).exists())

        with patch.object(assemble_materials, "build", build):
            assemble_materials.assemble(self.root, self.root, {"review": {}}, plan, checkpoint)
        self.assertEqual(checkpoints, [get_ident(), get_ident()])
        self.assertEqual((self.root / credit).read_bytes(), b"license")

    def test_concurrent_downloads_share_bytes_but_each_consumer_checks_its_pin(self):
        url = "https://example.org/shared.tar"
        digest = hashlib.sha256(b"source").hexdigest()

        def gather(name):
            return inputs.gather(self.root, {name: (url, digest)})

        def download(path, *_):
            with path.open("xb") as stream:
                stream.write(b"source")

        with patch.object(inputs, "download", side_effect=download) as fetch, ThreadPoolExecutor(2) as pool:
            first, second = pool.map(gather, ("one", "two"))
            fetch.assert_called_once()
            self.assertEqual(first[0]["one"], second[0]["two"])
            with self.assertRaisesRegex(ValueError, "Conflicting digest"):
                inputs.gather(self.root, {"three": (url, "0" * 64)})

    def test_makepkg_identity_and_missing_upstream(self):
        name = "materials/arch/demo-1:2-4.src.tar.gz"
        archive = self.root / "archive.tar.gz"
        entries = {"demo/PKGBUILD": b"recipe",
                   "demo/.SRCINFO": b"pkgbase = demo\n epoch = 1\n pkgver = 2\n pkgrel = 4\n"
                                    b" source = orig::https://example.org/archive\n"
                                    b" source = git+https://example.org/repo.git#tag=v2\n",
                   "demo/repo/objects/pack/objects.pack": b"pack"}
        inputs.tarball(archive, entries)
        with self.assertRaisesRegex(ValueError, "Missing source"):
            arch_sources.validate(archive, name)
        other = self.root / "complete.tar.gz"
        inputs.tarball(other, {**entries, "demo/orig": b"data"})
        arch_sources.validate(other, name)
        with self.assertRaisesRegex(ValueError, "metadata mismatch"):
            arch_sources.validate(other, name.replace("1:", "2:"))

    def test_isolated_makepkg_does_not_receive_credentials_or_mounts(self):
        name = "materials/arch/demo-1-2.src.tar.gz"
        with patch.dict("os.environ", {"GH_TOKEN": "private", "GITHUB_TOKEN": "private"}), \
                patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 1)) as run:
            with self.assertRaisesRegex(ValueError, "makepkg failed"):
                arch_sources.collect(self.root, name)
        command = run.call_args.args[0]
        self.assertIn("--cap-drop=ALL", command)
        self.assertIn("--security-opt=no-new-privileges", command)
        self.assertFalse({"--privileged", "--mount", "--volume", "-v", "-e"} & set(command))
        self.assertNotIn("private", run.call_args.kwargs["env"].values())
        self.assertFalse((self.root / name).exists())

    def test_mirror_miss_uses_recipe_but_checksum_failure_does_not(self):
        names = [f"materials/arch/{base}-1-1.src.tar.gz" for base in ("missing", "changed", "ok")]
        plan = {p: ("arch", "https://example.org/" + Path(p).name) for p in names}

        def acquire(path, method, origin, sha):
            if path.name.startswith("changed"):
                raise ValueError("wrong checksum")
            path.parent.mkdir(parents=True)
            path.write_bytes(b"verified")

        with patch.object(source_plan, "arch_index", return_value={Path(n).name for n in names[1:]}), \
                patch.object(recovery, "acquire", side_effect=acquire), patch.object(arch_sources, "collect") as build:
            recovery.restore(self.root, plan, dict.fromkeys(names, "sha"))
            build.assert_called_once_with(self.root, names[0])
        self.assertTrue((self.root / names[2]).is_file())

    def test_recover_only_the_pinned_nested_notice(self):
        data = b"actual notice"
        digest = hashlib.sha256(data).hexdigest()
        upstream = self.root / "upstream.tar.gz"
        inputs.tarball(upstream, {"tree/COPYING": data, "tree/LICENSE": b"modified"})
        package = "materials/arch/demo-1-1.src.tar.gz"
        (self.root / package).parent.mkdir(parents=True)
        inputs.tarball(self.root / package, {"demo/upstream.tar.gz": upstream})
        keep = f"materials/notices/demo/{digest[:12]}-COPYING"
        skip = "materials/notices/demo/000000000000-LICENSE"
        plan = {package: ("arch", "file"), keep: ("notice", "copy"), skip: ("notice", "license")}
        source_files.recover_notices(self.root, plan, {keep: digest, skip: "0" * 64}, None)
        self.assertEqual((self.root / keep).read_bytes(), data)
        self.assertFalse((self.root / skip).exists())

    def test_locked_downloads_and_reproducible_packaging(self):
        lock = b'[[package]]\nname="crate"\nversion="1.0"\nsource="registry+https://github.com/rust-lang/crates.io-index"\n'
        checksum = hashlib.sha256(b"bytes").hexdigest()
        locks = {"test.Cargo.lock": lock + f'checksum="{checksum}"'.encode()}
        dependency, = inputs.dependencies(locks).values()
        self.assertEqual(dependency, ("https://static.crates.io/crates/crate/crate-1.0.crate", checksum))
        fake = self.root / "fixture"
        fake.write_bytes(b"bytes")
        with patch.object(inputs, "download", side_effect=lambda dest, url, sha: dest.hardlink_to(fake)) as fetch:
            first, second = self.root / "one.gz", self.root / "two.gz"
            inputs.locked_bundle(self.root, first, "cargo", locks)
            inputs.locked_bundle(self.root, second, "cargo", locks)
            fetch.assert_called_once()
            self.assertEqual(first.read_bytes(), second.read_bytes())
            audit.verify_source(first, {"cargo/deps/cargo/crate-1.0.crate", "cargo/locks/test.Cargo.lock",
                                        "cargo/evidence/locked-dependencies.tsv"})
            with self.assertRaisesRegex(ValueError, "Conflicting digest"):
                inputs.gather(self.root, {"bad": (dependency[0], "0" * 64)})

    def test_python_and_git_locks_do_not_fall_back_to_latest(self):
        lock = b'[[package]]\nname="pkg"\nversion="2"\nsource={registry="https://pypi.org/simple"}\n'
        with self.assertRaises(KeyError):
            inputs.dependencies({"uv.lock": lock})
        python = lock + b'sdist={url="https://files.pythonhosted.org/p/pkg.tar.gz", hash="sha256:' + b"f"*64 + b'"}'
        self.assertIn("python/pkg.tar.gz", inputs.dependencies({"uv.lock": python}))
        vcs = b'[[package]]\nname="demo"\nversion="1"\nsource="git+https://github.com/org/demo#'
        with self.assertRaises(ValueError):
            inputs.dependencies({"Cargo.lock": vcs + b'main"'})
        url, = inputs.dependencies({"Cargo.lock": vcs + b"a" * 40 + b'"'}).values()
        self.assertTrue(url[0].endswith("a" * 40))

    def test_ubuntu_map_needs_exactly_one_shipped_package(self):
        credits = "libfoo:amd64 1:1.0: https://launchpad.net/ubuntu/+source/foo/1%3A1.0\n"
        rows = ["usr/lib/x86_64-linux-gnu/foo.so.1 libs/libfoo,libs/libother"]
        result = list(ubuntu_sources.mapping(["lib/foo.so.1.2.3"], credits, rows))
        self.assertEqual(result, [("lib/foo.so.1.2.3", "libfoo", "foo", "1:1.0")])
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            list(ubuntu_sources.mapping(["lib/foo.so.1"], credits + credits.replace("libfoo", "libother"), rows))

    def test_unsupported_deps_are_never_executed(self):
        with self.assertRaisesRegex(ValueError, "Unrecognized revision"):
            desktop_sources.libraries("  'src/third_party/angle':\n    run_command(),")

    def test_proposal_is_only_a_diff_and_can_be_applied(self):
        path = audit.MANIFESTS / "redistribution.toml"
        before = path.read_text()
        original = tomllib.loads(before)
        draft = {"target_commitish": "f" * 40, "tag_name": "2027.01.01"}
        new, plan, fresh = prepare.candidate_inputs(draft, {"sipdep-bureau-xfce-2027.01.01-x86_64.iso": "e" * 64})
        self.assertTrue(fresh)
        self.assertEqual(set(new["materials"]), set(plan))
        changes = {"materials/bureau-fffffff.tar.gz": "a" * 64, "materials/NOTICE.txt": "b" * 64}
        diff = prepare.proposal(new, changes, draft["tag_name"])
        subprocess.run(["git", "apply", "--check"], input=diff, text=True, check=True, cwd=audit.MANIFESTS.parent)
        self.assertEqual(path.read_text(), before)
        self.assertNotEqual(original["build_commit"], new["build_commit"])

    def test_missing_input_stops_verification_without_skipping_the_next_generator(self):
        plan = {"materials/NOTICE.txt": ("assemble", "notice"), "materials/tools/ntfs.tar": ("assemble", "ntfs")}
        policy = {"materials": dict.fromkeys(plan, "a" * 64), "review": {}}

        def build(name, target, *args):
            if name == "NOTICE.txt":
                raise ValueError("bad input")
            target.write_bytes(b"ok")

        with patch.object(assemble_materials, "build", build), patch.dict("os.environ", {"GITHUB_STEP_SUMMARY": ""}):
            assemble_materials.assemble(self.root, self.root, policy, plan, lambda: None)
            with self.assertRaisesRegex(ValueError, "1 unresolved"):
                prepare.report_candidates(self.root, plan, policy, False, "2026.12.27")
        self.assertEqual((self.root / "materials/tools/ntfs.tar").read_bytes(), b"ok")
