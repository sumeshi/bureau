# EZ Tools redistribution

Keep `/usr/share/licenses/eztools/` with the Bureau builds of the eleven command-line tools. The directory includes one `.LICENSE` file per source repository, the generated NuGet inventory in `packages.tsv` and the [dependency notices](../branding/licenses/eztools/NOTICE). The [build script](../scripts/eztools.py) prepares the sources for Linux. The live system uses Arch's shared `dotnet-runtime-10.0` package.

## How the image is built

The [lock file](../manifests/eztools.lock.toml) identifies the exact commits in [Eric Zimmerman's repositories](https://github.com/EricZimmerman), the SDK archive and NuGet packages. Each source archive includes its data files. The build targets `net10.0` on `linux-x64`, updates YamlDotNet to 18.1.2 and links the selected plugins against RECmd's RegistryPluginBase package. Only the build host needs the SDK.

Before restore, the builder removes the Exceptionless startup calls and package references. It replaces ServiceStack.Text with the .NET serializers, including an adapter for the original timestamp, flag and Jump List conventions. Compare parsed values when checking output. Formatting can differ, particularly for XML. EvtxECmd and RECmd use the local data shipped with the image in place of downloading updates.

The live system retains Arch's .NET license and third-party notices. The EZ Tools notice directory also contains `dotnet-10-ThirdPartyNotices.txt` for the .NET 10 components.

## What the notices cover

- The upstream applications, companion libraries and [RegistryPlugins](https://github.com/EricZimmerman/RegistryPlugins) use the MIT license. `RECmd.LICENSE` applies to both RECmd and rla. `AppCompatCacheParser.LICENSE` also covers AppCompatCache. Preserve the plugin license when distributing the RECmd plugins separately.
- bstrings uses [DiscUtils 0.16.13](https://github.com/DiscUtils/DiscUtils/blob/59d7cadab839c6d8dfcf52f8be5efe6d2ced190f/LICENSE.txt). Other tools use the LTRData.DiscUtils fork. The MIT notices cover the Core, Ntfs and Streams assemblies from both projects.
- The MIT notices include the [Bureau JSON adapter](../scripts/ez/BureauJson.cs), [Costura](https://github.com/Fody/Costura/blob/6.2.0/LICENSE) code embedded in the applications and both [YamlDotNet](https://github.com/aaubry/YamlDotNet/blob/96e95091cd4f554fe0e6b5adfdd78032aed87272/LICENSE.txt) and [LibYAML](https://github.com/aaubry/YamlDotNet/blob/96e95091cd4f554fe0e6b5adfdd78032aed87272/LICENSE-libyaml) credits. Costura's embedded loader can be absent from the published NuGet inventory.
- Bureau uses the Apache-2.0 option for [CsvHelper](https://www.nuget.org/packages/CsvHelper/34.1.0). The same [license text](../branding/licenses/eztools/Apache-2.0.txt) covers FluentValidation, Serilog, its console and file sinks and SQLitePCLRaw.
- Keep the [SQLitePCLRaw notices](../branding/licenses/eztools/SQLitePCLRaw-NOTICE.txt) with the native SQLite library used by AmcacheParser. They include the blessing for the SQLite source code. The [System.Security.Permissions notices](../branding/licenses/eztools/System.Security.Permissions-NOTICES.txt) come from `THIRD-PARTY-NOTICES.TXT` in the [NuGet package](https://www.nuget.org/packages/System.Security.Permissions/4.5.0).

## Updating a dependency

Compare the staged `packages.tsv` with the previous build. Review the license expression or URL and copyright in each changed NuGet package's `.nuspec` file. Check its archive and source repository for additional notices. Include native libraries, embedded assemblies, generated loaders and any new plugin dependencies. Update the [notice files](../branding/licenses/eztools/) before distributing the new build.

The build rejects Exceptionless and ServiceStack packages and checks the restored and published dependency lists against the lock file. The current notices exclude both.
