"""Package the WordPress plugin ZIP for local distribution."""
import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SOURCE = Path(__file__).resolve().parent
PACKAGE = "launcheronos-daily-log-distribution"
VERSION = "1.0.3"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir.resolve() / f"{PACKAGE}_{VERSION}_all.deb"
    with TemporaryDirectory() as folder:
        stage = Path(folder)
        stage.chmod(0o755)
        control = stage / "DEBIAN/control"
        control.parent.mkdir()
        control.write_text(f"""Package: {PACKAGE}
Version: {VERSION}
Architecture: all
Section: web
Priority: optional
Maintainer: ZhouAndrew <zhouandrew@users.noreply.github.com>
Depends: xdg-utils
Description: LauncherOnOS Daily Log installer for WordPress
 Provides the ZIP for installation in the WordPress admin.
""")
        share = stage / "usr/share/launcheronos-daily-log"
        share.mkdir(parents=True)
        with ZipFile(share / f"launcheronos-daily-log-{VERSION}.zip", "w") as archive:
            for name in ("launcheronos-daily-log.php", "README.md"):
                entry = ZipInfo(f"launcheronos-daily-log/{name}", (2026, 12, 5, 0, 0, 0))
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, (SOURCE / name).read_bytes(), compress_type=ZIP_DEFLATED)
        subprocess.run(
            ["dpkg-deb", "-Zxz", "-z6", "--threads-max=1", "--root-owner-group",
             "--build", str(stage), str(output)],
            check=True, env={"PATH": "/usr/bin:/bin", "SOURCE_DATE_EPOCH": "1796457600"},
        )

if __name__ == "__main__":
    main()
