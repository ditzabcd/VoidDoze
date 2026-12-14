#!/usr/bin/env python3
"""Exercise the one-shot Action, boot hook, installer, and XML overlay under BusyBox ash mocks."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUSYBOX = shutil.which("busybox") or "/usr/lib/initcpio/busybox"
MOCK = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
p=Path(os.environ["MOCK_DB"])
d=json.loads(p.read_text()); a=sys.argv[1:]; name=Path(sys.argv[0]).name
d.setdefault("calls", []).append([name, *a])
rc=0
def listed(pkg):
    return any(line.split(",")[1] == pkg for line in d["whitelist"] if "," in line)
def category(pkg, cat):
    return any(line.split(",")[0] == cat and line.split(",")[1] == pkg
               for line in d["whitelist"] if "," in line)
if name == "settings":
    if a[:3] == ["get", "global", "device_idle_constants"]:
        print(d["constants"])
    elif a[:3] == ["put", "global", "device_idle_constants"]:
        if d.get("write_fail"): rc=1
        else: d["constants"]=a[3]
    elif a[:3] == ["delete", "global", "device_idle_constants"]:
        if d.get("write_fail"): rc=1
        else: d["constants"]="null"
    else: rc=2
elif name == "dumpsys":
    if a[:1] != ["deviceidle"]:
        rc=1
    elif d.get("dump_fail"):
        rc=1
    else:
        if not d.get("dump_key_missing"):
            value=d.get("effective_override")
            if value is None:
                constants=d["constants"]
                entries={} if constants == "null" else dict(
                    item.split("=",1) for item in constants.split(",") if "=" in item)
                ms=entries.get("light_after_inactive_to", "300000")
                try: value=f"+{int(ms)//1000}s0ms" if int(ms)%1000 == 0 else f"+{ms}ms"
                except ValueError: value=ms
            print(f"    light_after_inactive_to={value}")
        light="false" if d.get("light_disabled") else "true"
        if not d.get("light_enabled_unknown"):
            print(f"mLightEnabled={light} mDeepEnabled=true")
        print("mState=ACTIVE mLightState=ACTIVE mScreenOn=true mCharging=false")
elif name == "cmd":
    if a[:1] != ["deviceidle"]:
        rc=2
    else:
        sub=a[1] if len(a) > 1 else ""
        if sub == "whitelist":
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
        elif sub == "sys-whitelist":
            for arg in a[2:]:
                if not arg: continue
                sig, pkg = arg[0], arg[1:]
                if sig == "-":
                    d["whitelist"]=[line for line in d["whitelist"]
                                    if not ("," in line and line.split(",")[1] == pkg)]
                elif sig == "+" and not listed(pkg):
                    d["whitelist"].append(f"system,{pkg},10118")
        else:
            rc=2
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


def main():
    if not Path(BUSYBOX).is_file():
        raise SystemExit("BusyBox with ash is required; set PATH to an installed BusyBox.")
    scripts = list(ROOT.glob("*.sh")) + [ROOT / "META-INF/com/google/android/update-binary"]
    for script in scripts:
        subprocess.run([BUSYBOX, "ash", "-n", str(script)], check=True)

    with tempfile.TemporaryDirectory(prefix="voiddoze-", dir="/tmp/opencode") as temp:
        base = Path(temp)
        module = base / "module"
        module.mkdir()
        for script in ROOT.glob("*.sh"):
            shutil.copy2(script, module / script.name)
        bindir = base / "bin"
        bindir.mkdir()
        for name in ("settings", "dumpsys", "cmd", "id", "getprop"):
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
        marker = base / "metamodule"
        marker.touch()
        modules_root = base / "modules"
        modules_root.mkdir()
        env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", MOCK_DB=str(db),
                   KSU="true", ROOT=str(rootfs), METAMODULE_MARKER=str(marker),
                   MODULES_ROOT=str(modules_root))

        def reset(constants="null", **kwargs):
            shutil.rmtree(module / "state", ignore_errors=True)
            data = dict(constants=constants, calls=[],
                        whitelist=["system-excidle,com.google.android.gms,10118",
                                   "system-excidle,com.android.vending,10117",
                                   "system,com.android.vending,10117",
                                   "user,com.google.android.gms,10118"])
            data.update(kwargs)
            db.write_text(json.dumps(data))

        def read():
            return json.loads(db.read_text())

        def run(script="action.sh", *args, success=True, env_override=None):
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

        def journal():
            path = module / "state/whitelist"
            return path.read_text().splitlines() if path.is_file() else []

        def cmd_calls():
            return [call for call in read()["calls"] if call[0] == "cmd"]

        # Default KSU Action applies once, reports the framework value, then toggles to restore.
        reset("custom=7,light_after_inactive_to=20000,another=ok", props={
            "ro.build.version.release": "15", "ro.build.version.sdk": "35",
            "ro.product.model": "test", "ro.soc.model": "test-soc"})
        result = run()
        assert "CONFIGURED: Settings.Global light_after_inactive_to=10000 ms" in result.stdout
        assert "Framework effective value: +10s0ms (matches" in result.stdout
        assert "com.google.android.gms user entry removed" in result.stdout
        assert "XML overlay applies after reboot" in result.stdout
        assert read()["constants"] == "custom=7,another=ok,light_after_inactive_to=10000"
        assert not has_category("com.google.android.gms", "user")
        assert has_category("com.google.android.gms", "system-excidle")
        assert has_category("com.android.vending", "system")
        assert has_category("com.android.vending", "system-excidle")
        assert journal() == ["user:com.google.android.gms"]
        assert all(call[1:3] == ["deviceidle", "whitelist"] for call in cmd_calls())
        writes = [call for call in read()["calls"] if call[:2] == ["settings", "put"]]
        assert len(writes) == 1
        result = run("action.sh", "status")
        assert "VoidDoze setting: managed; restore available" in result.stdout
        assert "user entry removed by VoidDoze (restore available)" in result.stdout
        assert "DeviceIdle state (observation only)" in result.stdout
        assert not any(call[0] in ("pm", "device_config") for call in read()["calls"])
        run()
        assert read()["constants"] == "custom=7,light_after_inactive_to=20000,another=ok"
        assert has_category("com.google.android.gms", "user")
        assert has_category("com.google.android.gms", "system-excidle")
        assert has_category("com.android.vending", "system")
        assert not journal()
        assert not (module / "state/original").exists()

        # Boot hook applies once and exits silently; auto_off suppresses it after a restore.
        reset("custom=boot,light_after_inactive_to=20000")
        (module / "auto_off").unlink(missing_ok=True)
        result = run("boot-completed.sh")
        assert result.stdout.strip() == ""
        assert read()["constants"] == "custom=boot,light_after_inactive_to=10000"
        assert not has_category("com.google.android.gms", "user")
        assert has_category("com.google.android.gms", "system-excidle")
        assert has_category("com.android.vending", "system")
        assert journal() == ["user:com.google.android.gms"]
        (module / "auto_off").touch()
        reset("custom=optout,light_after_inactive_to=20000")
        result = run("boot-completed.sh")
        assert result.stdout.strip() == "" and read()["constants"] == "custom=optout,light_after_inactive_to=20000"
        assert has_category("com.google.android.gms", "user")
        (module / "auto_off").unlink()
        run()
        assert read()["constants"] == "custom=optout,light_after_inactive_to=10000"
        assert not has_category("com.google.android.gms", "user")
        assert not (module / "auto_off").exists()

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
        assert (rootfs / "product/etc/sysconfig/google.xml").read_text() == GOOGLE_XML
        assert (rootfs / "system/etc/sysconfig/system-google.xml").read_text() == GOOGLE_XML
        assert (rootfs / "system/etc/permissions/platform.xml").read_text() == PLATFORM_XML
        shutil.rmtree(module / "product")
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
        (old_module / "product/etc/sysconfig/google.xml").write_text("patched\n")
        (old_module / "system/etc/permissions/platform.xml").write_text("patched\n")
        targets = ('com.google.android.gms', 'com.android.vending')
        patched_google = "\n".join(
            line for line in GOOGLE_XML.splitlines()
            if not any(target in line for target in targets)) + "\n"
        patched_platform = "\n".join(
            line for line in PLATFORM_XML.splitlines()
            if 'allow-in-idle-user-app package="com.android.vending"' not in line) + "\n"
        (rootfs / "product/etc/sysconfig/google.xml").write_text(patched_google)
        (rootfs / "system/etc/permissions/platform.xml").write_text(patched_platform)
        result = install(upgrade_module, {"OLD_MODULE": str(old_module)})
        assert result.returncode == 0, result.stdout + result.stderr
        upgraded_google = upgrade_module / "product/etc/sysconfig/google.xml"
        upgraded_platform = upgrade_module / "system/etc/permissions/platform.xml"
        assert upgraded_google.is_file() and upgraded_platform.is_file()
        assert not any(target in upgraded_google.read_text() for target in targets)
        assert "allow-in-idle-user-app package=\"com.android.vending\"" not in upgraded_platform.read_text()
        (rootfs / "product/etc/sysconfig/google.xml").write_text(GOOGLE_XML)
        (rootfs / "system/etc/permissions/platform.xml").write_text(PLATFORM_XML)

        # A mountless metamodule (VoidZMount) declares metamodule=true instead
        # of creating /data/adb/metamodule, so marker-only detection is wrong.
        vzm = modules_root / "voidzmount"
        vzm.mkdir()
        (vzm / "module.prop").write_text("id=voidzmount\nmetamodule=true\n")
        missing_marker = str(base / "missing-metamodule")
        result = install(module, {"METAMODULE_MARKER": missing_marker})
        assert result.returncode == 0, result.stdout + result.stderr
        assert (module / "product/etc/sysconfig/google.xml").is_file()
        shutil.rmtree(module / "product")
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
        assert "allow-in-idle-user-app package=\"com.android.vending\"" not in (
            magisk_module / "system/etc/permissions/platform.xml").read_text()
        assert "allow-in-power-save package=\"com.google.android.gms\"" not in magisk_overlay.read_text()
        assert "allow-in-power-save-except-idle package=\"com.android.vending\"" not in magisk_overlay.read_text()

        # A KernelSU install without any active metamodule refuses to ship an
        # overlay that cannot be injected.
        result = install(module, {"METAMODULE_MARKER": missing_marker,
                                  "MODULES_ROOT": str(empty_root)})
        assert result.returncode != 0 and "metamodule" in result.stdout

        # Null original is restored using settings delete, not an empty profile string.
        reset()
        run()
        assert read()["constants"] == "light_after_inactive_to=10000"
        run()
        assert read()["constants"] == "null"
        assert any(call[:3] == ["settings", "delete", "global"] for call in read()["calls"])

        # A ROM without the key is never written; explicit light-idle disable also skips.
        reset("custom=1")
        result = run()
        assert "does not define light_after_inactive_to" in result.stdout
        assert read()["constants"] == "custom=1" and not (module / "state").exists()
        assert not any(call[:2] == ["settings", "put"] for call in read()["calls"])
        reset("light_after_inactive_to=20000", light_disabled=True)
        result = run()
        assert "framework reports light idle disabled" in result.stdout
        assert read()["constants"] == "light_after_inactive_to=20000" and not (module / "state").exists()
        reset("light_after_inactive_to=20000", light_enabled_unknown=True)
        run()
        assert read()["constants"] == "light_after_inactive_to=10000"

        # A failed dump does not block the verified setting write on ROMs that hide the dump.
        reset("custom=1,light_after_inactive_to=20000", dump_fail=True)
        run()
        assert read()["constants"] == "custom=1,light_after_inactive_to=10000"

        # Do not claim success if Settings command fails; retain the original for retry/restore.
        reset("custom=9,light_after_inactive_to=20000", write_fail=True)
        result = run(success=False)
        assert "Settings.Global write failed" in result.stdout
        assert (module / "state/original").read_text().strip() == "custom=9,light_after_inactive_to=20000"
        data = read(); data["write_fail"] = False; db.write_text(json.dumps(data))
        run("action.sh", "apply")
        assert read()["constants"] == "custom=9,light_after_inactive_to=10000"
        run("action.sh", "restore")
        assert read()["constants"] == "custom=9,light_after_inactive_to=20000"

        # Framework output is reported honestly when Settings and effective state disagree.
        reset("custom=5,light_after_inactive_to=20000", effective_override="5m")
        result = run("action.sh", "apply")
        assert "does not confirm the requested 10000 ms" in result.stdout
        assert read()["constants"] == "custom=5,light_after_inactive_to=10000"
        run("action.sh", "restore")

        # External changes are not overwritten; conflict remains recoverable.
        reset("custom=2,light_after_inactive_to=20000")
        run("action.sh", "apply")
        data = read(); data["constants"] = "custom=changed"; db.write_text(json.dumps(data))
        result = run("action.sh", "restore", success=False)
        assert "CONFLICT: Settings.Global changed outside VoidDoze" in result.stdout
        assert read()["constants"] == "custom=changed" and (module / "state/original").exists()

        # Uninstall entry point uses the same verified rollback path.
        reset("custom=uninstall,light_after_inactive_to=20000")
        run("action.sh", "apply")
        run("uninstall.sh")
        assert read()["constants"] == "custom=uninstall,light_after_inactive_to=20000"
        assert has_category("com.google.android.gms", "user")
        assert has_category("com.google.android.gms", "system-excidle")

        # A conflicting uninstall preserves its journal outside the removed module.
        reset("custom=uninstall,light_after_inactive_to=20000")
        recovery_root = base / "adb"
        recovery_module = base / "recovery-module"
        recovery_module.mkdir()
        for script in ROOT.glob("*.sh"):
            destination = recovery_module / script.name
            shutil.copy2(script, destination)
            destination.write_text(destination.read_text().replace("/data/adb", str(recovery_root)))
        run(str(recovery_module / "action.sh"), "apply")
        data = read(); data["constants"] = "custom=changed"; db.write_text(json.dumps(data))
        result = run(str(recovery_module / "uninstall.sh"), success=False)
        assert "snapshot preserved" in result.stdout
        pending = recovery_root / "VoidDoze-restore"
        assert (pending / "original").read_text().strip() == "custom=uninstall,light_after_inactive_to=20000"
        assert (pending / "applied").read_text().strip() == "custom=uninstall,light_after_inactive_to=10000"
        assert (pending / "whitelist").is_file()

        # Reinstall imports the pending journal, allowing a later safe restore retry.
        reinstalled = base / "reinstalled"
        reinstalled.mkdir()
        for script in ROOT.glob("*.sh"):
            destination = reinstalled / script.name
            shutil.copy2(script, destination)
            destination.write_text(destination.read_text().replace("/data/adb", str(recovery_root)))
        install_env = dict(env)
        install_recovery = f'''
ui_print() {{ :; }}
abort() {{ printf '%s\\n' "$1"; exit 1; }}
set_perm() {{ :; }}
set_perm_recursive() {{ :; }}
MODPATH='{reinstalled}'
API=35
BOOTMODE=true
. "$MODPATH/customize.sh"
'''
        result = subprocess.run([BUSYBOX, "ash", "-c", install_recovery], env=install_env,
                                text=True, capture_output=True)
        assert result.returncode == 0, result.stdout + result.stderr
        assert (reinstalled / "state/original").read_text().strip() == "custom=uninstall,light_after_inactive_to=20000"
        result = run(str(reinstalled / "action.sh"), success=False)
        assert "CONFLICT: Settings.Global changed outside VoidDoze" in result.stdout
        assert pending.is_dir()
        data = read(); data["constants"] = "custom=uninstall,light_after_inactive_to=10000"; db.write_text(json.dumps(data))
        run(str(reinstalled / "action.sh"))
        assert read()["constants"] == "custom=uninstall,light_after_inactive_to=20000"
        assert not pending.exists()

        # Recover a journal interrupted before the applied value was recorded.
        reset("custom=partial,light_after_inactive_to=20000")
        (module / "state").mkdir()
        (module / "state/original").write_text("custom=partial,light_after_inactive_to=20000\n")
        result = run("action.sh", "restore")
        assert "Already at original value" in result.stdout
        assert not (module / "state/original").exists()

        reset("custom=partial")
        (module / "state").mkdir()
        (module / "state/applied").write_text("unrelated=applied\n")
        result = run("action.sh", "restore", success=False)
        assert "original snapshot is missing" in result.stdout
        assert read()["constants"] == "custom=partial"
        shutil.rmtree(module / "state")
        (module / "auto_off").unlink(missing_ok=True)

        # An already matching value is left unmanaged, so Action does not claim ownership.
        reset("other=1,light_after_inactive_to=10000")
        result = run("action.sh", "apply")
        assert "Already set to 10000 ms by another source" in result.stdout
        assert not (module / "state/original").exists()
        shutil.rmtree(module / "state", ignore_errors=True)

        # Disabled modules allow a safe restore, but cannot apply a new change.
        reset("custom=3,light_after_inactive_to=20000")
        before = db.read_text()
        run("action.sh", "status")
        assert db.read_text() != before  # The mock records reads; setting value remains unchanged.
        assert read()["constants"] == "custom=3,light_after_inactive_to=20000" and not (module / "state").exists()
        run("action.sh", "apply")
        (module / "disable").touch()
        result = run(success=False)
        assert "RESTORED: original Settings.Global value verified." in result.stdout
        assert read()["constants"] == "custom=3,light_after_inactive_to=20000"
        result = run("action.sh", "apply", success=False)
        assert "Module is disabled" in result.stdout and read()["constants"] == "custom=3,light_after_inactive_to=20000"
        (module / "disable").unlink()
        data = read(); data["uid"] = "2000"; db.write_text(json.dumps(data))
        result = run("action.sh", "apply", success=False)
        assert result.returncode != 0 and "Root access required" in result.stdout
        assert read()["constants"] == "custom=3,light_after_inactive_to=20000"

        # No GMS/package/charging/CPU/kernel write APIs are called by the Action.
        assert not any(call[0] in ("pm", "device_config") for call in read()["calls"])
        for call in read()["calls"]:
            assert call[0] != "dumpsys" or call[1:] == ["deviceidle"]

        # Upgrade from legacy VoidDoze asks its existing action to restore before installation.
        legacy = base / "legacy"
        legacy.mkdir()
        (legacy / "module.prop").write_text("id=VoidDoze\nversion=1.1.0\nversionCode=110\n")
        marker_path = base / "legacy-restored"
        (legacy / "action.sh").write_text(
            f'#!/system/bin/sh\n[ "$1" = restore ] || exit 2\nprintf restored > "{marker_path}"\n')
        (legacy / "action.sh").chmod(0o755)
        customize = (module / "customize.sh").read_text().replace(
            "OLD=${OLD_MODULE:-/data/adb/modules/VoidDoze}", f"OLD='{legacy}'")
        (module / "customize.sh").write_text(customize)
        result = install(module)
        assert result.returncode == 0, result.stdout + result.stderr
        assert marker_path.read_text() == "restored"

        # Upgrade between current versions copies the rollback journal unchanged.
        current = base / "current"
        (current / "state").mkdir(parents=True)
        (current / "module.prop").write_text("id=VoidDoze\nversion=1.2.0\nversionCode=120\n")
        (current / "state/original").write_text("custom=keep\n")
        (current / "state/applied").write_text("custom=keep,light_after_inactive_to=10000\n")
        (module / "customize.sh").write_text(
            customize.replace(f"OLD='{legacy}'", f"OLD='{current}'"))
        result = install(module)
        assert result.returncode == 0, result.stdout + result.stderr
        assert (module / "state/original").read_text() == "custom=keep\n"

        # Legacy restore failure blocks the upgrade instead of silently losing state.
        failing = base / "failing-legacy"
        failing.mkdir()
        (failing / "module.prop").write_text("id=VoidDoze\nversion=1.1.0\nversionCode=110\n")
        (failing / "action.sh").write_text('#!/system/bin/sh\nexit 1\n')
        (failing / "action.sh").chmod(0o755)
        (module / "customize.sh").write_text(customize.replace(f"OLD='{legacy}'", f"OLD='{failing}'"))
        result = install(module)
        assert result.returncode != 0 and "Legacy restore failed" in result.stdout

    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("package", ROOT / "tools/package.py")
    package = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package)
    archive = package.package()
    with zipfile.ZipFile(archive) as zipped:
        assert zipped.testzip() is None
        names = set(zipped.namelist())
        assert names == set(package.FILES)
        assert {"module.prop", "action.sh", "customize.sh", "uninstall.sh",
                "boot-completed.sh"} <= names
        assert not {"lib.sh", "components.sh", "xml.sh", "service.sh", "post-fs-data.sh"} & names
        assert not any(name.startswith(("state/", ".git/")) for name in names)
        for name in ("action.sh", "customize.sh", "uninstall.sh", "boot-completed.sh",
                     "META-INF/com/google/android/update-binary"):
            assert (zipped.getinfo(name).external_attr >> 16) & 0o111 == 0o111
    first = archive.read_bytes()
    package.package()
    assert archive.read_bytes() == first, "Packaging must be reproducible"
    prop = (ROOT / "module.prop").read_text()
    metadata = json.loads((ROOT / "module.json").read_text())
    assert "version=1.3.0" in prop and "versionCode=130" in prop
    assert archive.name in metadata["zipUrl"]
    print("PASS: XML overlay, boot auto-apply, GMS whitelist, verified setting, recovery, packaging.")


if __name__ == "__main__":
    main()
