"""Build the pinned Eric Zimmerman command line tools for an offline Linux guest."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import tomllib

if __package__:
    from . import eztools_offline
else:
    import eztools_offline

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "manifests/eztools.lock.toml"
PROJECTS = eztools_offline.PROJECTS


def project_paths(src):
    for name in PROJECTS:
        repo = "evtx" if name == "EvtxECmd" else name
        yield src / repo / name / f"{name}.csproj"


def use_dotnet_json(directory):
    """Use System.Text.Json with each upstream command's own formatting callbacks."""
    for path in directory.glob("*.cs"):
        text = path.read_text(encoding="utf-8-sig")
        if "using ServiceStack;" not in text:
            continue
        text = text.replace("using ServiceStack;", "using Bureau;").replace("using ServiceStack.Text;", "")
        text = re.sub(r"(?m)^ *JsConfig(?:\.DateHandler|<\w+\?>\.SerializeFn) = .*;\n", "", text)
        text = re.sub(r"JsConfig<(\w+)>\.SerializeFn = (\w+);", r"BureauJson.Format<\1>(\2);", text)
        text = text.replace("ServiceStack.Text.JsConfig.IncludeNullValues = true;", "BureauJson.IncludeNulls();")
        text = text.replace("ServiceStack.Text.JsConfig.IncludeNullValuesInDictionaries = true;", "")
        if path.name == "Program.cs" and directory.name in ("RECmd", "EvtxECmd"):
            text = re.sub(r'If true, the latest (?:batch files|maps) from https://[^"]+',
                          'Disabled in Bureau. Offline data is updated with the image.', text)
            # Both upstream --sync implementations replace files in the installation tree.
            text, count = re.subn(
                r"(?ms)^( +)private static void UpdateFromRepo\(\).*?^\1}",
                r'\1private static void UpdateFromRepo() => throw new NotSupportedException('
                r'"Bureau ships pinned offline data. Use the image builder to update it.");',
                text,
            )
            if count != 1:
                raise ValueError(f"Unexpected update method in {path}")
        if "JsConfig" in text:
            raise ValueError(f"Unhandled JSON configuration in {path}")
        path.write_text(text, encoding="utf-8")
    shutil.copyfile(ROOT / "scripts/ez/BureauJson.cs", directory / "BureauJson.cs")


def prepare(src):
    eztools_offline.prepare(src)
    libraries = [src / "AmcacheParser/Amcache/Amcache.csproj", src / "RBCmd/RecycleBin/RecycleBin.csproj"]
    plugins = [plugin_path(src, name) for name in PLUGINS]
    for project in [*project_paths(src), src / "evtx/evtx/evtx.csproj", *libraries, *plugins]:
        text = project.read_text(encoding="utf-8-sig")
        text = text.replace("net472;net10.0", "net10.0").replace("netstandard2.0", "net10.0")
        text = text.replace('Include="YamlDotNet" Version="18.1.0"', 'Include="YamlDotNet" Version="18.1.2"')
        # These .NET Framework compatibility packages are already part of .NET 10.
        text = re.sub(r'<PackageReference Include="System\.(?:Net\.Http|Private\.Uri|Text\.RegularExpressions|'
                      r'Text\.Encoding\.CodePages)" Version="[^"]+"\s*/>', "", text)
        if project in plugins:
            # Compile against exactly the same ABI as the packaged RECmd.
            text = text.replace(r'<ProjectReference Include="..\RegistryPluginBase\RegistryPluginBase.csproj" />',
                                '<PackageReference Include="RegistryPluginBase" Version="2026.10.7" />')
        elif project not in libraries:
            text, count = re.subn(r'<PackageReference Include="ServiceStack\.Text" Version="[^"]+"\s*/>', "", text)
            if count != 1:
                raise ValueError(f"Expected a ServiceStack.Text reference in {project}")
            use_dotnet_json(project.parent)
        project.write_text(text, encoding="utf-8")


PLUGINS = ("MountedDevices", "USB", "USBSTOR", "UserAssist", "RecentDocs", "RunMRU", "KnownNetworks",
           "TimeZoneInformation", "Services", "TaskCache", "Uninstall", "TypedURLs")


def plugin_path(src, name):
    prefix = "RegistryExplorer" if name == "MountedDevices" else "RegistryPlugin"
    return src / "RegistryPlugins" / f"{prefix}.{name}" / f"RegistryPlugin.{name}.csproj"


def plugin_solution(src):
    solution = src / "plugins.slnx"
    entries = [f'<Project Path="{plugin_path(src, name).relative_to(src)}" />' for name in PLUGINS]
    solution.write_text("<Solution>\n" + "\n".join(entries) + "\n</Solution>\n")
    return solution


def inputs(lock):
    yield "sdk", lock["sdk"]
    for name, source in lock["source"].items():
        commit = source["commit"]
        if not re.fullmatch(r"[a-zA-Z]+", name) or not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise ValueError(f"Invalid source: {name}")
        url = f"https://codeload.github.com/EricZimmerman/{name}/tar.gz/{commit}"
        yield name, {"url": url, "sha256": source["sha256"]}
    for group in ("runtime", "build"):
        for package, digest in lock[group].items():
            if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[0-9]+(?:\.[0-9]+)+", package):
                raise ValueError(f"Invalid package: {package}")
            if package.lower().startswith(("exceptionless", "servicestack")):
                raise ValueError(f"Excluded package: {package}")
            name = package.lower().replace("/", ".") + ".nupkg"
            url = f"https://api.nuget.org/v3-flatcontainer/{package.lower()}/{name}"
            yield name, {"url": url, "sha256": digest}


def assets(lock, asset, download=False):
    def get(item):
        name, spec = item
        return name, asset(spec, download=download)

    with ThreadPoolExecutor(max_workers=5) as workers:
        return dict(workers.map(get, inputs(lock)))


def read_lock():
    return tomllib.loads(LOCK.read_text())


def unpack(work, lock, files, notices):
    src = work / "src"
    with tarfile.open(files["sdk"]) as bundle:
        bundle.extractall(work / "sdk", filter="data")
    shutil.copyfile(work / "sdk/ThirdPartyNotices.txt", notices / "dotnet-10-ThirdPartyNotices.txt")
    for name, spec in lock["source"].items():
        with tarfile.open(files[name]) as bundle:
            bundle.extractall(src, filter="data")
        repo = src / name
        (src / f"{name}-{spec['commit']}").rename(repo)
        license_file, = (f for f in repo.iterdir() if f.name.lower() in ("license", "license.md"))
        shutil.copyfile(license_file, notices / f"{name}.LICENSE")
    feed = work / "feed"
    feed.mkdir()
    for name, path in files.items():
        if name.endswith(".nupkg"):
            os.link(path, feed / name)
    return src


def build_environment(work):
    home = work / "home"
    home.mkdir()
    return dict(os.environ, PATH=f"{work}/sdk:{os.environ['PATH']}", HOME=str(home),
                DOTNET_ROOT=str(work / "sdk"), DOTNET_CLI_HOME=str(home), DOTNET_NOLOGO="1",
                DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_GENERATE_ASPNET_CERTIFICATE="false",
                DOTNET_ADD_GLOBAL_TOOLS_TO_PATH="false", DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="1",
                GIT_CEILING_DIRECTORIES=str(work), NUGET_PACKAGES=str(work / "packages"))


def publish(src, dest, env):
    def dotnet(action, project, *args):
        subprocess.run(["dotnet", action, project, "-c", "Release", "--source", src.parent / "feed",
                        "-v:q", "-m:2", *args], cwd=src, env=env, check=True)

    for project in project_paths(src):
        print(f"Building {project.stem}", flush=True)
        dotnet("publish", project, "-f", "net10.0", "-r", "linux-x64", "--no-self-contained",
               "-p:UseAppHost=false", "-o", dest / project.stem)
    dotnet("build", plugin_solution(src))
    plugins = dest / "RECmd/Plugins"
    plugins.mkdir()
    for name in PLUGINS:
        project = plugin_path(src, name)
        dll = project.parent / "bin/Release/net10.0" / project.with_suffix(".dll").name
        shutil.copyfile(dll, plugins / dll.name)

    shutil.copytree(src / "evtx/evtx/Maps", dest / "EvtxECmd/Maps")
    shutil.copytree(src / "RECmd/BatchExamples", dest / "RECmd/BatchExamples")


def packages(paths):
    result = set()
    for path in paths:
        for name, info in json.loads(path.read_text())["libraries"].items():
            if info["type"] == "package":
                result.add(name)
    return result


def inventory(src, dest, lock, notices):
    restored = packages(src.glob("**/obj/project.assets.json"))
    published = packages(dest.glob("*/*.deps.json"))
    published.update(packages(src.glob("RegistryPlugins/*/bin/Release/net10.0/*.deps.json")))
    expected = set(lock["runtime"])
    if published != expected or restored != expected | set(lock["build"]):
        raise ValueError(f"Unexpected EZ Tools dependency changes: {published ^ expected}, "
                         f"{restored ^ (expected | set(lock['build']))}")
    rows = ["package\tversion"] + [name.replace("/", "\t") for name in sorted(published, key=str.casefold)]
    (notices / "packages.tsv").write_text("\n".join(rows) + "\n")


def check_commands(bindir, src, env):
    work = src.parent

    def run(name, *args, check=True):
        return subprocess.run([bindir / name, *args], cwd=work, env=env, check=check,
                              timeout=30, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    for name in PROJECTS:
        run(name, "--help")
    for name in ("EvtxECmd", "RECmd"):
        result = run(name, "--sync", check=False)
        if not result.returncode or "Bureau ships pinned offline data" not in result.stdout:
            raise ValueError(f"Expected offline-only {name}")

    # Exercise the JSON adapter on the upstream generated MFT fixture.
    output = work / "json"
    output.mkdir()
    run("mftecmd", "-f", src / "MFTECmd/MFTECmd.Test/TestFiles/Generated/$MFT", "--json", output)
    report, = output.glob("*.json")
    records = [json.loads(line) for line in report.read_text(encoding="utf-8-sig").splitlines()]
    if len(records) != 50 or records[0]["FileName"] != "$MFT" or records[0]["SiFlags"] != "Hidden|System":
        raise ValueError("Unexpected MFTECmd JSON export")


def install(root, asset):
    lock = read_lock()
    files = assets(lock, asset)
    dest = root / "opt/bureau/eztools"
    notices = root / "usr/share/licenses/eztools"
    shutil.copytree(ROOT / "branding/licenses/eztools", notices)
    bindir = root / "usr/local/bin"
    bindir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        work = Path(tmp)
        src = unpack(work, lock, files, notices)
        prepare(src)
        env = build_environment(work)
        publish(src, dest, env)
        inventory(src, dest, lock, notices)
        for name in PROJECTS:
            script = dest / name / name
            script.write_text(
                '#!/bin/sh\nset -eu\n'
                'here=$(dirname "$(readlink -f "$0")")\n'
                'export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1\n'
                f'exec dotnet "$here/{name}.dll" "$@"\n'
            )
            script.chmod(0o755)
            for command in (name, name.lower()):
                (bindir / command).symlink_to(os.path.relpath(script, bindir))
        check_commands(bindir, src, env)
    shutil.copyfile(LOCK, dest.parent / LOCK.name)
