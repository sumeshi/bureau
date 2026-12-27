from pathlib import Path
import tempfile
import unittest

from scripts import eztools
from scripts.eztools_offline import PROJECTS, prepare


class BuildInputs(unittest.TestCase):
    def test_locked_dependencies(self):
        lock = eztools.read_lock()
        self.assertEqual(set(lock["source"]), (set(PROJECTS) - {"EvtxECmd"}) | {"evtx", "RegistryPlugins"})
        self.assertTrue(set(lock["runtime"]).isdisjoint(lock["build"]))
        files = dict(eztools.inputs(lock))
        self.assertEqual(len(files), 1 + len(lock["source"]) + len(lock["runtime"]) + len(lock["build"]))
        for spec in files.values():
            self.assertRegex(spec["sha256"], r"^[a-f0-9]{64}$")
            self.assertTrue(spec["url"].startswith("https://"))

    def test_blocked_dependencies_cannot_be_restored(self):
        for package in ("Exceptionless/6.2.0", "ServiceStack.Text/10.0.0"):
            lock = eztools.read_lock()
            lock["runtime"][package] = "0" * 64
            with self.assertRaisesRegex(ValueError, "Excluded package"):
                list(eztools.inputs(lock))


class OfflineTools(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name)
        self.files = {}
        for name in PROJECTS:
            directory = self.src / ("evtx" if name == "EvtxECmd" else name) / name
            directory.mkdir(parents=True)
            project = directory / f"{name}.csproj"
            program = directory / "Program.cs"
            project.write_bytes(
                b'<PackageReference Include="Exceptionless" Version="6.2.0" />\r\n'
                b'<PackageReference Include="Serilog" Version="4.4.1" />\r\n'
            )
            program.write_bytes(
                b'using Exceptionless;\n'
                b'    ExceptionlessClient.Default.Startup("' + b'x' * 40 + b'");\n'
                b'    return exitCode;\n'
            )
            self.files[project] = project.read_bytes()
            self.files[program] = program.read_bytes()

    def test_removes_reporting_and_preserves_local_handling(self):
        prepare(self.src)
        for path, original in self.files.items():
            self.assertEqual(path.read_bytes(), original.splitlines(keepends=True)[-1])

    def test_unexpected_references_stop_preparation_before_writes(self):
        program = self.src / "AmcacheParser/AmcacheParser/Program.cs"
        for extra in (b"using Exceptionless;\n", b"ExceptionlessClient.Default.Shutdown();\n"):
            program.write_bytes(self.files[program] + extra)
            with self.assertRaisesRegex(ValueError, "Exceptionless"):
                prepare(self.src)
            self.assertEqual(program.read_bytes(), self.files[program] + extra)
            program.write_bytes(self.files[program])
            self.assertTrue(all(path.read_bytes() == old for path, old in self.files.items()))
