# Replacing Trivium's Ubuntu libraries

1. Copy the AppImage from `/opt/bureau/trivium` to a writable directory.
   Run `./Trivium_0.8.0_amd64.AppImage --appimage-extract`. The extracted
   application directory is `squashfs-root`.
2. Look up the AppImage path, Ubuntu binary package, source package and
   version in `evidence/ubuntu/libraries.tsv`. Verify the source files with
   the SHA-256 values in `evidence/ubuntu/downloads.tsv`. Its paths are
   relative to `sources/ubuntu`.
3. In an Ubuntu 22.04 amd64 build environment with the package's build
   dependencies installed, run `dpkg-source -x` on its `.dsc` under
   `sources/ubuntu`. Edit the extracted source and run
   `dpkg-buildpackage -b -us -uc` in that directory.
4. Unpack the rebuilt binary package with `dpkg-deb -x package.deb staging`.
   Copy the modified library to its mapped paths under `squashfs-root`.
   Preserve the ABI, SONAME and links. Trivium may carry several copies
   under different names. Replace all matching copies.
5. If module lists or schemas changed, regenerate the affected files.
   GdkPixbuf uses `gdk-pixbuf-query-loaders` for `loaders.cache`, GTK uses
   `gtk-query-immodules-3.0` for `immodules.cache` and GIO uses
   `gio-querymodules` for `giomodule.cache`. Keep module paths relative
   as in the original caches. For schemas run
   `glib-compile-schemas squashfs-root/usr/share/glib-2.0/schemas`.
6. Run `./squashfs-root/AppRun` in a desktop session and exercise the
   changed library. The extracted tree can run directly. To make a new
   AppImage, use `appimagetool` on the modified tree.
