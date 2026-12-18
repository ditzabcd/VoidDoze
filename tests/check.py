#!/usr/bin/env python3
"""Exercise the silent boot hook, installer, and XML overlay under BusyBox ash mocks."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUSYBOX = shutil.which("busybox") or "/usr/lib/initcpio/busybox"
PROFILE = "light_after_inactive_to=10000,inactive_to=20000,idle_after_inactive_to=0,flex_time_short=1000"
MOCK = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
p=Path(os.environ["MOCK_DB"])
d=json.loads(p.read_text()); a=sys.argv[1:]; name=Path(sys.argv[0]).name
d.setdefault("calls", []).append([name, *a])
rc=0
def category(pkg, cat):
    return any(line.split(",")[0] == cat and line.split(",")[1] == pkg
               for line in d["whitelist"] if "," in line)
if name == "settings":
    if a[:3] == ["get", "global", "device_idle_constants"]:
        if d.get("get_fail"): rc=1
        else: print(d["constants"])
    elif a[:3] == ["put", "global", "device_idle_constants"]:
        if d.get("write_fail"): rc=1
        else: d["constants"]=a[3]
    elif a[:3] == ["delete", "global", "device_idle_constants"]:
        if d.get("write_fail"): rc=1
        else: d["constants"]="null"
    else: rc=2
elif name == "cmd":
    if a[:2] != ["deviceidle", "whitelist"]:
        rc=2
    else:
        if len(a) == 2:
            print("\n".join(d["whitelist"]))
        else:
            for arg in a[2:]:
                if not arg: continue
                sig, pkg = arg[0], arg[1:]
                before=list(d["whitelist"])
                if sig == "-":
                    d["whitelist"]=[line for line in d["whitelist"]
                                    if not (line.startswith("user,")
                                            and line.split(",")[1] == pkg)]
                    if d["whitelist"] == before: rc=1
                elif sig == "+" and not category(pkg, "user"):
                    d["whitelist"].append(f"user,{pkg},10118")
elif name == "dumpsys":
    if a[:1] != ["deviceidle"]:
        rc=1
elif name == "id":
    print(d.get("uid", "0"))
elif name == "getprop":
    print(d.get("props", {}).get(a[0], ""))
p.write_text(json.dumps(d))
sys.exit(rc)
'''

GOOGLE_XML = '''<?xml version="1.0" encoding="utf-8"?>
<config>
    <allow-in-power-save package="com.google.android.gms" />
    <allow-in-data-usage-save package="com.google.android.gms" />
    <allow-unthrottled-location package="com.google.android.gms" />
    <allow-ignore-location-settings package="com.google.android.gms" attributionTag="com.google.android.gms.thunderbird" />
    <allow-in-power-save package="com.google.ambient.streaming" />
    <allow-in-power-save-except-idle package="com.android.vending" />
    <allow-in-power-save-except-idle package="com.google.android.apps.turbo" />
</config>
'''

PLATFORM_XML = '''<?xml version="1.0" encoding="utf-8"?>
<permissions>
    <allow-in-power-save package="com.example.keep" />
    <allow-in-idle-user-app package="com.android.vending" />
</permissions>
'''

DOZE_JSON = '''{
    "version": "1.0",
    "enable": "true",
    "allow-in-idle-user-app": [
        "com.example.keep",
        "com.android.vending",
        "com.google.android.gms",
        "com.google.android.gsf",
        "com.transsion.keep"
    ],
    "allow-in-power-save-except-idle": [
        "com.other.keep"
    ]
}
'''


def main():
    if not Path(BUSYBOX).is_file():
        raise SystemExit("BusyBox with ash is required; set PATH to an installed BusyBox.")

    scripts = list(ROOT.glob("*.sh")) + [ROOT / "META-INF/com/google/android/update-binary"]
    for script in scripts:
        subprocess.run([BUSYBOX, "ash", "-n", str(script)], check=True)
    for removed in ("action.sh", "uninstall.sh"):
        assert not (ROOT / removed).exists(), f"{removed} must not exist"

    with tempfile.TemporaryDirectory(prefix="voiddoze-", dir="/tmp/opencode") as temp:
        base = Path(temp)
        module = base / "module"
        module.mkdir()
        for script in ROOT.glob("*.sh"):
            shutil.copy2(script, module / script.name)
        bindir = base / "bin"
        bindir.mkdir()
        for name in ("settings", "cmd", "dumpsys", "id", "getprop"):
            path = bindir / name
            path.write_text(MOCK)
            path.chmod(0o755)
        db = base / "android.json"
        rootfs = base / "rootfs"
        (rootfs / "product/etc/sysconfig").mkdir(parents=True)
        (rootfs / "product/etc/sysconfig/google.xml").write_text(GOOGLE_XML)
        (rootfs / "system/etc/sysconfig").mkdir(parents=True)
        (rootfs / "system/etc/sysconfig/system-google.xml").write_text(GOOGLE_XML)
        (rootfs / "system/etc/permissions").mkdir(parents=True)
        (rootfs / "system/etc/permissions/platform.xml").write_text(PLATFORM_XML)
        doze_rel = "system_ext/etc/vconfig/tranusf/config/doze/doze.json"
        (rootfs / doze_rel).parent.mkdir(parents=True)
        (rootfs / doze_rel).write_text(DOZE_JSON)
        marker = base / "metamodule"
        marker.touch()
        modules_root = base / "modules"
        modules_root.mkdir()
        env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", MOCK_DB=str(db),
                   KSU="true", ROOT=str(rootfs), METAMODULE_MARKER=str(marker),
                   MODULES_ROOT=str(modules_root))

        def reset(constants="null", **kwargs):
            data = dict(constants=constants, calls=[],
                        whitelist=["system-excidle,com.google.android.gms,10118",
                                   "system-excidle,com.android.vending,10117",
                                   "system,com.android.vending,10117",
                                   "user,com.google.android.gms,10118",
                                   "user,com.google.android.gsf,10119"])
            data.update(kwargs)
            db.write_text(json.dumps(data))

        def read():
            return json.loads(db.read_text())

        def run(script="boot-completed.sh", *args, env_override=None, success=True):
            run_env = dict(env)
            if env_override:
                run_env.update(env_override)
            script_path = Path(script)
            if not script_path.is_absolute():
                script_path = module / script_path
            result = subprocess.run([BUSYBOX, "ash", str(script_path), *args], env=run_env,
                                    text=True, capture_output=True, timeout=60)
            if success:
                assert result.returncode == 0, result.stdout + result.stderr
            return result

        def install(modpath, override=None):
            install_env = dict(env)
            if override:
                install_env.update(override)
            install_script = f'''
ui_print() {{ :; }}
abort() {{ printf '%s\\n' "$1"; exit 1; }}
set_perm() {{ :; }}
set_perm_recursive() {{ :; }}
MODPATH='{modpath}'
API=35
BOOTMODE=true
. "$MODPATH/customize.sh"
'''
            return subprocess.run([BUSYBOX, "ash", "-c", install_script], env=install_env,
                                  text=True, capture_output=True)

        def has_pkg(pkg):
            return any(line.split(",")[1] == pkg for line in read()["whitelist"] if "," in line)

        def has_category(pkg, cat):
            return any(line.split(",")[0] == cat and line.split(",")[1] == pkg
                       for line in read()["whitelist"] if "," in line)

        # Replace all entry delays, including OxygenOS's pending delay and flex.
        reset("custom=7,light_after_inactive_to=20000,inactive_to=60000,another=ok,idle_after_inactive_to=60000,flex_time_short=60000")
        result = run()
        assert result.stdout.strip() == "" and result.stderr.strip() == ""
        assert read()["constants"] == "custom=7,another=ok," + PROFILE
        assert not has_category("com.google.android.gms", "user")
        assert not has_category("com.google.android.gsf", "user")
        assert has_category("com.google.android.gms", "system-excidle")
        assert has_category("com.android.vending", "system")
        assert has_category("com.android.vending", "system-excidle")
        assert all(call[1:3] == ["deviceidle", "whitelist"] for call in read()["calls"]
                   if call[0] == "cmd")

        # Idempotent: a second run writes nothing.
        data = read(); data["calls"] = []; db.write_text(json.dumps(data))
        run()
        assert not any(call[:2] == ["settings", "put"] for call in read()["calls"])
        assert read()["constants"] == "custom=7,another=ok," + PROFILE

        # A null/empty base profile becomes exactly the two managed timers.
        reset("null")
        run()
        assert read()["constants"] == PROFILE
        assert not has_category("com.google.android.gms", "user")

        # Unreadable Settings still cleans the user allowlist but writes no timer.
        reset("custom=keep,light_after_inactive_to=20000", get_fail=True)
        run()
        assert read()["constants"] == "custom=keep,light_after_inactive_to=20000"
        assert not has_category("com.google.android.gms", "user")
        assert not any(call[:2] == ["settings", "put"] for call in read()["calls"])

        # A disabled or pending-removal module does nothing at boot.
        for flag in ("disable", "remove"):
            reset("custom=off,light_after_inactive_to=20000")
            (module / flag).touch()
            run()
            assert read()["constants"] == "custom=off,light_after_inactive_to=20000"
            assert has_category("com.google.android.gms", "user")
            (module / flag).unlink()

        # KernelSU/meta-overlayfs reads partition roots, not system/product.
        reset()
        assert install(module).returncode == 0
        overlay = module / "product/etc/sysconfig/google.xml"
        assert overlay.is_file()
        assert (module / "system").is_dir()
        assert not (module / "system/product").exists()
        patched = overlay.read_text()
        assert "allow-in-power-save package=\"com.google.android.gms\"" not in patched
        assert "allow-in-data-usage-save package=\"com.google.android.gms\"" not in patched
        assert "allow-unthrottled-location package=\"com.google.android.gms\"" not in patched
        assert "allow-ignore-location-settings package=\"com.google.android.gms\"" not in patched
        assert "allow-in-power-save-except-idle package=\"com.android.vending\"" not in patched
        assert "com.google.ambient.streaming" in patched
        system_overlay = module / "system/etc/sysconfig/system-google.xml"
        assert system_overlay.is_file()
        assert "allow-in-power-save package=\"com.google.android.gms\"" not in system_overlay.read_text()
        permissions_overlay = module / "system/etc/permissions/platform.xml"
        assert permissions_overlay.is_file()
        assert "allow-in-idle-user-app package=\"com.android.vending\"" not in permissions_overlay.read_text()
        assert "allow-in-power-save package=\"com.example.keep\"" in permissions_overlay.read_text()
        doze_overlay = module / doze_rel
        doze_data = json.loads(doze_overlay.read_text())
        assert doze_data["allow-in-idle-user-app"] == [
            "com.example.keep", "com.transsion.keep"]
        assert doze_data["allow-in-power-save-except-idle"] == ["com.other.keep"]
        assert doze_data["enable"] == "true"
        assert (rootfs / "product/etc/sysconfig/google.xml").read_text() == GOOGLE_XML
        assert (rootfs / "system/etc/sysconfig/system-google.xml").read_text() == GOOGLE_XML
        assert (rootfs / "system/etc/permissions/platform.xml").read_text() == PLATFORM_XML
        assert (rootfs / doze_rel).read_text() == DOZE_JSON
        assert not (module / "state").exists()
        shutil.rmtree(module / "product")
        shutil.rmtree(module / "system_ext")
        shutil.rmtree(module / "system")

        # In-place upgrade: the active module already exposes patched files, so
        # the visible source no longer contains target lines. The new install
        # must preserve those overlays instead of dropping them.
        upgrade_module = base / "upgrade-module"
        upgrade_module.mkdir()
        for script in ROOT.glob("*.sh"):
            shutil.copy2(script, upgrade_module / script.name)
        old_module = base / "old-VoidDoze"
        old_module.mkdir()
        (old_module / "module.prop").write_text("id=VoidDoze\nversionCode=130\n")
        (old_module / "product/etc/sysconfig").mkdir(parents=True)
        (old_module / "system/etc/permissions").mkdir(parents=True)
        old_doze_dir = old_module / "system_ext/etc/vconfig/tranusf/config/doze"
        old_doze_dir.mkdir(parents=True)
        (old_module / "product/etc/sysconfig/google.xml").write_text("patched\n")
        (old_module / "system/etc/permissions/platform.xml").write_text("patched\n")
        (old_doze_dir / "doze.json").write_text("{}\n")
        targets = ('com.google.android.gms', 'com.android.vending')
        patched_google = "\n".join(
            line for line in GOOGLE_XML.splitlines()
            if not any(target in line for target in targets)) + "\n"
        patched_platform = "\n".join(
            line for line in PLATFORM_XML.splitlines()
            if 'allow-in-idle-user-app package="com.android.vending"' not in line) + "\n"
        (rootfs / "product/etc/sysconfig/google.xml").write_text(patched_google)
        (rootfs / "system/etc/permissions/platform.xml").write_text(patched_platform)
        (rootfs / doze_rel).write_text(DOZE_JSON.replace(
            '        "com.android.vending",\n', "").replace(
            '        "com.google.android.gms",\n', "").replace(
            '        "com.google.android.gsf",\n', ""))
        result = install(upgrade_module, {"OLD_MODULE": str(old_module)})
        assert result.returncode == 0, result.stdout + result.stderr
        upgraded_google = upgrade_module / "product/etc/sysconfig/google.xml"
        upgraded_platform = upgrade_module / "system/etc/permissions/platform.xml"
        upgraded_doze = upgrade_module / doze_rel
        assert upgraded_google.is_file() and upgraded_platform.is_file()
        assert upgraded_doze.is_file()
        assert not any(target in upgraded_google.read_text() for target in targets)
        assert "allow-in-idle-user-app package=\"com.android.vending\"" not in upgraded_platform.read_text()
        assert json.loads(upgraded_doze.read_text())["allow-in-idle-user-app"] == [
            "com.example.keep", "com.transsion.keep"]
        (rootfs / "product/etc/sysconfig/google.xml").write_text(GOOGLE_XML)
        (rootfs / "system/etc/permissions/platform.xml").write_text(PLATFORM_XML)
        (rootfs / doze_rel).write_text(DOZE_JSON)

        # A mountless metamodule (VoidZMount) declares metamodule=true instead
        # of creating /data/adb/metamodule, so marker-only detection is wrong.
        vzm = modules_root / "voidzmount"
        vzm.mkdir()
        (vzm / "module.prop").write_text("id=voidzmount\nmetamodule=true\n")
        missing_marker = str(base / "missing-metamodule")
        result = install(module, {"METAMODULE_MARKER": missing_marker})
        assert result.returncode == 0, result.stdout + result.stderr
        assert (module / "product/etc/sysconfig/google.xml").is_file()
        assert json.loads((module / doze_rel).read_text())[
            "allow-in-idle-user-app"] == ["com.example.keep", "com.transsion.keep"]
        shutil.rmtree(module / "product")
        shutil.rmtree(module / "system_ext")
        shutil.rmtree(module / "system")

        # A disabled metamodule is not active and must not satisfy the check.
        (vzm / "disable").touch()
        result = install(module, {"METAMODULE_MARKER": missing_marker})
        assert result.returncode != 0 and "metamodule" in result.stdout
        empty_root = base / "empty-modules"
        empty_root.mkdir()

        # Magisk uses system/product/ and never sees the KernelSU layout.
        magisk_module = base / "magisk-module"
        magisk_module.mkdir()
        for script in ROOT.glob("*.sh"):
            shutil.copy2(script, magisk_module / script.name)
        result = install(magisk_module, {"KSU": "", "KSU_NEXT": "", "KSU_VER_CODE": "",
                                         "METAMODULE_MARKER": str(base / "missing")})
        assert result.returncode == 0, result.stdout + result.stderr
        magisk_overlay = magisk_module / "system/product/etc/sysconfig/google.xml"
        assert magisk_overlay.is_file()
        assert not (magisk_module / "product").exists()
        assert not (magisk_module / "system/system").exists()
        assert (magisk_module / "system/etc/sysconfig/system-google.xml").is_file()
        assert (magisk_module / "system/etc/permissions/platform.xml").is_file()
        magisk_doze = magisk_module / "system" / doze_rel
        assert magisk_doze.is_file()
        assert json.loads(magisk_doze.read_text())["allow-in-idle-user-app"] == [
            "com.example.keep", "com.transsion.keep"]
        assert not (magisk_module / "system_ext").exists()
        assert "allow-in-idle-user-app package=\"com.android.vending\"" not in (
            magisk_module / "system/etc/permissions/platform.xml").read_text()
        assert "allow-in-power-save package=\"com.google.android.gms\"" not in magisk_overlay.read_text()
        assert "allow-in-power-save-except-idle package=\"com.android.vending\"" not in magisk_overlay.read_text()
        assert not (magisk_module / "state").exists()

        # A KernelSU install without any active metamodule refuses to ship an
        # overlay that cannot be injected.
        result = install(module, {"METAMODULE_MARKER": missing_marker,
                                  "MODULES_ROOT": str(empty_root)})
        assert result.returncode != 0 and "metamodule" in result.stdout

        # XOS 16 doze.json uses CRLF; the filter must remove entries and keep
        # the resulting file valid JSON.
        (rootfs / doze_rel).write_bytes(DOZE_JSON.replace("\n", "\r\n").encode())
        result = install(module)
        assert result.returncode == 0, result.stdout + result.stderr
        crlf_overlay = module / doze_rel
        crlf_data = json.loads(crlf_overlay.read_bytes())
        assert crlf_data["allow-in-idle-user-app"] == [
            "com.example.keep", "com.transsion.keep"]
        assert b"\r\n" in crlf_overlay.read_bytes()
        assert (rootfs / doze_rel).read_bytes() == DOZE_JSON.replace(
            "\n", "\r\n").encode()
        (rootfs / doze_rel).write_text(DOZE_JSON)

        # Optionally exercise the installer on XML pulled read-only from a ROM.
        if len(sys.argv) > 1:
            actual = Path(sys.argv[1]).read_text()
            (rootfs / "product/etc/sysconfig/google.xml").write_text(actual)
            result = install(module)
            assert result.returncode == 0, result.stdout + result.stderr
            patched = ET.parse(module / "product/etc/sysconfig/google.xml").getroot()
            original = ET.fromstring(actual)
            exemptions = {"allow-in-power-save", "allow-in-data-usage-save",
                          "allow-unthrottled-location", "allow-ignore-location-settings",
                          "allow-in-power-save-except-idle", "allow-in-idle-user-app"}
            def element(node):
                return (node.tag, node.attrib, (node.text or "").strip(),
                        [element(child) for child in node])
            expected = [element(node) for node in original
                        if not (node.tag in exemptions and node.get("package") in
                                ("com.google.android.gms", "com.android.vending"))]
            assert [element(node) for node in patched] == expected
            assert (rootfs / "product/etc/sysconfig/google.xml").read_text() == actual
            if len(sys.argv) > 2:
                actual_doze = Path(sys.argv[2]).read_bytes()
                (rootfs / doze_rel).write_bytes(actual_doze)
                result = install(module)
                assert result.returncode == 0, result.stdout + result.stderr
                patched_doze = json.loads((module / doze_rel).read_bytes())
                original_doze = json.loads(actual_doze)
                blocked = {"com.google.android.gms", "com.google.android.gsf",
                           "com.android.vending"}
                for key, value in original_doze.items():
                    if isinstance(value, list):
                        expected_list = [item for item in value if item not in blocked]
                        assert patched_doze[key] == expected_list
                    else:
                        assert patched_doze[key] == value
                assert b"\r\n" in (module / doze_rel).read_bytes()
                assert (rootfs / doze_rel).read_bytes() == actual_doze

        # Boot makes no package, charging, CPU, kernel, or device_config writes.
        reset("light_after_inactive_to=20000")
        run()
        for call in read()["calls"]:
            assert call[0] not in ("pm", "device_config")
            assert call[0] != "dumpsys" or call[1:] == ["deviceidle", "whitelist"]
            assert call[0] != "cmd" or call[1:2] == ["deviceidle"]

    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("package", ROOT / "tools/package.py")
    package = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package)
    archive = package.package()
    with zipfile.ZipFile(archive) as zipped:
        assert zipped.testzip() is None
        names = set(zipped.namelist())
        assert names == set(package.FILES)
        assert {"module.prop", "customize.sh", "boot-completed.sh"} <= names
        assert not {"action.sh", "uninstall.sh", "lib.sh", "service.sh",
                    "post-fs-data.sh"} & names
        assert not any(name.startswith(("state/", ".git/")) for name in names)
        for name in ("customize.sh", "boot-completed.sh",
                     "META-INF/com/google/android/update-binary"):
            assert (zipped.getinfo(name).external_attr >> 16) & 0o111 == 0o111
    first = archive.read_bytes()
    package.package()
    assert archive.read_bytes() == first, "Packaging must be reproducible"
    prop = (ROOT / "module.prop").read_text()
    metadata = json.loads((ROOT / "module.json").read_text())
    assert "version=1.4.3" in prop and "versionCode=143" in prop
    assert archive.name in metadata["zipUrl"]
    print("PASS: XML overlay, silent boot timers, user allowlist, installer layouts, packaging.")


if __name__ == "__main__":
    main()
