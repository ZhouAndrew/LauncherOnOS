"""Build the native WordPress plugin ZIP (no Debian package)."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SOURCE = Path(__file__).resolve().parent
VERSION = "1.0.3"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / f"launcheronos-daily-log-{VERSION}.zip"
    with ZipFile(output, "w") as archive:
        for name in ("launcheronos-daily-log.php", "README.md"):
            entry = ZipInfo(f"launcheronos-daily-log/{name}", (2026, 12, 5, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, (SOURCE / name).read_bytes(), compress_type=ZIP_DEFLATED)
    print(output)


if __name__ == "__main__":
    main()
