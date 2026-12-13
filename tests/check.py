#!/usr/bin/env python3
"""Exercise actual module scripts under ash with fake Android commands."""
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
MOCK = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
p=Path(os.environ["MOCK_DB"])
d=json.loads(p.read_text()); a=sys.argv[1:]; name=Path(sys.argv[0]).name
rc=0
if name == "settings":
    if a[:3] == ["get","global","device_idle_constants"]: print(d["constants"])
    elif a[0] == "put":
        if d.get("write_fail",False): rc=1
        else: d["constants"]=a[3]
    elif a[0] == "delete":
        if d.get("write_fail",False): rc=1
        else: d["constants"]="null"
    else: rc=2
elif name == "id": print("0")
elif name == "dumpsys":
    cmd=a[1] if len(a)>1 else "dump"
    if cmd == "whitelist":
        if d.get("gms",True): print("system,com.google.android.gms,10012")
        print("system-excidle,com.google.android.gms,10012")
        if d.get("user",False): print("user,com.google.android.gms,10012")
    elif cmd == "help": print("sys-whitelist" if d.get("supported",True) else "whitelist")
    elif cmd == "sys-whitelist":
        if not d.get("supported",True): rc=1
        elif a[2].startswith("-"): d["gms"]=False
        else: d["gms"]=True
    else: print("  mState=INACTIVE mLightState=INACTIVE mCharging=false")
p.write_text(json.dumps(d))
sys.exit(rc)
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
        for name in ("settings", "dumpsys", "id"):
            path = bindir / name
            path.write_text(MOCK)
            path.chmod(0o755)
        db = base / "android.json"
        env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", MOCK_DB=str(db))

        def reset(constants="null", **kwargs):
            shutil.rmtree(module / "state", ignore_errors=True)
            data = dict(constants=constants, gms=True)
            data.update(kwargs)
            db.write_text(json.dumps(data))

        def read():
            return json.loads(db.read_text())

        def run(script="action.sh", *args, success=True):
            result = subprocess.run([BUSYBOX, "ash", str(module / script), *args], env=env,
                                    text=True, capture_output=True, timeout=60)
            if success:
                assert result.returncode == 0, result.stdout + result.stderr
            return result

        reset()
        run()
        applied = read()["constants"]
        assert "inactive_to=60000" in applied and read()["gms"] is False
        assert (module / "state/original").read_text().strip() == "null"
        run()  # Repeated manual Actions must not overwrite the original backup.
        assert (module / "state/original").read_text().strip() == "null"
        assert "Profile: applied" in run("action.sh", "status").stdout
        assert "GMS Doze: no full system/user exemption" in run("action.sh", "status").stdout
        assert "battery-saver-only exemption" in run("action.sh", "status").stdout
        run("uninstall.sh")
        assert read()["constants"] == "null" and read()["gms"] is True

        original = "idle_to=3600000,inactive_to=999,custom_key=42,light_after_inactive_to=111"
        reset(original, gms=False)
        run()
        assert read()["constants"].startswith("idle_to=3600000,custom_key=42,")
        run("action.sh", "restore")
        assert read()["constants"] == original and read()["gms"] is False

        reset(user=True)
        run()
        assert read()["gms"] is True and not (module / "state/gms-system").exists()
        assert "system and user exemptions present" in run("action.sh", "status").stdout
        run("uninstall.sh")

        reset(supported=False)
        run()
        assert read().get("gms", True) and not (module / "state/gms-system").exists()
        assert "full system exemption STILL PRESENT" in run("action.sh", "status").stdout

        # GMS-only Action changes the allowlist, but not global Doze timers.
        reset(constants="custom_key=7")
        before = read()["constants"]
        assert "Removed the full GMS system" in run("action.sh", "gms").stdout
        assert read()["constants"] == before and read()["gms"] is False
        run("uninstall.sh")
        assert read()["constants"] == before and read()["gms"] is True

        reset(constants="custom_key=7", user=True)
        before = read()["constants"]
        result = run("action.sh", "gms")
        assert "GMS user exemption found; left unchanged." in result.stdout
        assert read()["constants"] == before and read()["gms"] is True
        assert not (module / "state").exists()

        reset()
        run()
        data = read()
        data["constants"] = "custom_key=99"
        db.write_text(json.dumps(data))
        run(success=False)
        assert read()["constants"] == "custom_key=99"
        result = run("uninstall.sh", success=False)
        assert result.returncode != 0 and read()["constants"] == "custom_key=99"
        assert (module / "state/original").exists() and read()["gms"] is True

        reset(write_fail=True)
        result = run(success=False)
        assert result.returncode != 0 and read()["constants"] == "null"
        data = read()
        data["write_fail"] = False
        db.write_text(json.dumps(data))
        run()
        assert read()["constants"] != "null"
        run("uninstall.sh")
        assert not (module / "state/applied").exists()

        reset()
        run()
        data = read()
        data["write_fail"] = True
        db.write_text(json.dumps(data))
        result = run("uninstall.sh", success=False)
        assert result.returncode != 0 and (module / "state/original").exists()
        data = read()
        data["write_fail"] = False
        db.write_text(json.dumps(data))
        run("uninstall.sh")
        assert read()["constants"] == "null" and read()["gms"] is True

        reset()
        before = db.read_text()
        run("action.sh", "status")
        assert db.read_text() == before and not (module / "state").exists()
        reset()
        (module / "disable").touch()
        result = run(success=False)
        assert result.returncode != 0
        assert read()["constants"] == "null"
        (module / "disable").unlink()

        reset()
        install = f'''
ui_print() {{ printf '%s\\n' "$1"; }}
abort() {{ printf '%s\\n' "$1"; exit 1; }}
set_perm() {{ :; }}
set_perm_recursive() {{ :; }}
MODPATH='{module}'
API=35
BOOTMODE=true
. "$MODPATH/customize.sh"
'''
        result = subprocess.run([BUSYBOX, "ash", "-c", install], env=env, capture_output=True)
        assert result.returncode == 0, result.stderr
        assert (module / "skip_mount").exists()
        assert read()["constants"] == "null" and not (module / "state").exists()
        result = subprocess.run([BUSYBOX, "ash", "-c", install.replace("API=35", "API=22")],
                                env=env, capture_output=True)
        assert result.returncode != 0

        result = subprocess.run([BUSYBOX, "ash", "-c", install.replace("BOOTMODE=true", "BOOTMODE=false")],
                                env=env, capture_output=True)
        assert result.returncode != 0

        # Exercise customize.sh's real upgrade copy against a fake old module.
        old = base / "old"
        (old / "state").mkdir(parents=True)
        (old / "state/original").write_text("custom_key=old\n")
        installer = module / "customize.sh"
        installer.write_text(installer.read_text().replace("OLD=/data/adb/modules/VoidDoze", f"OLD='{old}'"))
        result = subprocess.run([BUSYBOX, "ash", "-c", install], env=env, capture_output=True)
        assert result.returncode == 0, result.stderr
        assert (module / "state/original").read_text() == "custom_key=old\n"

    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("package", ROOT / "tools/package.py")
    package = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package)
    archive = package.package()
    with zipfile.ZipFile(archive) as zipped:
        assert zipped.testzip() is None
        assert set(zipped.namelist()) == set(package.FILES)
        assert "module.prop" in zipped.namelist()
        assert not any(name.startswith(("system/", ".git/", "state/")) for name in zipped.namelist())
        assert (zipped.getinfo("action.sh").external_attr >> 16) & 0o111 == 0o111
        boot_hooks = {"service.sh", "post-fs-data.sh", "boot-completed.sh", "post-mount.sh",
                      "emulated-soft-reboot.sh", "late-load.sh", "system.prop"}
        assert not boot_hooks.intersection(zipped.namelist())
        assert not any(name.startswith(("initrc/", "preinit/")) for name in zipped.namelist())
    first = archive.read_bytes()
    package.package()
    assert archive.read_bytes() == first, "Packaging must be reproducible"
    metadata = json.loads((ROOT / "module.json").read_text())
    assert archive.name in metadata["zipUrl"]
    print("PASS: manual Action, read-only status, no boot hooks, idle merge/rollback/conflicts/write failures, GMS exemptions, installer and reproducible ZIP.")


if __name__ == "__main__":
    main()
