# Rebuilding ntfsdump and ntfsfind with modified libraries

The Linux executables are Nuitka one-file bundles. Rebuild the bundle to
replace a Python extension or a library compiled into an extension.

1. Extract the corresponding ntfsdump or ntfsfind project archive. Use its
   `.github/workflows/build-binaries.yaml` for the Linux build prerequisites,
   compiler and Nuitka options. Install CPython 3.13 and uv.
2. In the project directory run `uv sync --locked`. Extract the relevant
   libewf-python, libvhdi-python, libvmdk-python or pytsk3 source from
   `ntfs/deps/python`. Modify the bundled library or replace its sources,
   preserving the extension's ABI. For pytsk3 see also the Sleuth Kit source.
3. Run `uv pip install --reinstall --no-deps /path/to/modified/source`
   in that project. Check the imported module in the virtual environment.
4. Repeat the Linux Nuitka build from the workflow with `uv run --no-sync`
   in place of `uv run --locked` to preserve the replacement. Use a fresh
   output directory. Run the resulting executable with `--help` and
   `--version`, then repeat the workflow's sample-volume checks.
