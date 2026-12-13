#!/usr/bin/env python3
"""Compress module sources only; no compilation or dependency downloads."""
import hashlib
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "module.prop", "customize.sh", "service.sh", "uninstall.sh", "lib.sh",
    "voiddoze.sh", "action.sh", "skip_mount", "README.md", "LICENSE",
    "CHANGELOG.md", "META-INF/com/google/android/update-binary",
    "META-INF/com/google/android/updater-script",
)


def package():
    version = re.search(r"^version=(.+)$", (ROOT / "module.prop").read_text(), re.M)[1]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Invalid module version")
    target = ROOT / f"VoidDoze-v{version}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in FILES:
            data = (ROOT / name).read_bytes()
            if b"\r" in data:
                raise ValueError(f"Non-LF line ending: {name}")
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 13, 0, 0, 0))
            info.create_system = 3
            executable = name.endswith(".sh") or name.endswith("update-binary")
            info.external_attr = (0o100755 if executable else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data, compresslevel=9)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    target.with_suffix(".zip.sha256").write_text(f"{digest}  {target.name}\n")
    print(f"{target.name}: {target.stat().st_size} bytes\nSHA256: {digest}")
    return target


if __name__ == "__main__":
    package()
