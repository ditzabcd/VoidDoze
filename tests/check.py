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
elif name == "device_config":
    d.setdefault("device_config", {})
    if a[:2] == ["list", "device_idle"]:
        for key,value in d["device_config"].items(): print(f"{key}={value}")
    elif a[:2] == ["put", "device_idle"]:
        if d.get("device_config_fail",False): rc=1
        else: d["device_config"][a[2]]=a[3]
    elif a[:2] == ["delete", "device_idle"]:
        if d.get("device_config_fail",False): rc=1
        else: d["device_config"].pop(a[2],None)
    else: rc=2
elif name == "id": print("0")
elif name == "pm":
    if a[:2] == ["list", "users"]:
        for u in d.get("users", [0]): print(f"UserInfo{{{u}:User{u}:13}}")
    elif a[:2] == ["list", "packages"]:
        user=a[a.index("--user")+1] if "--user" in a else "0"
        if int(user) in d.get("users", [0]): print("package:com.google.android.gms")
    elif a and a[0] in ("disable", "enable", "default-state"):
        user=a[a.index("--user")+1]
        component=a[-1].split("/",1)[-1]
        if a[0] == "default-state": d.setdefault("components", {}).pop(f"{user}:{component}",None)
        else: d.setdefault("components", {})[f"{user}:{component}"] = {
            "disable":"disabled", "enable":"enabled"}[a[0]]
    else: rc=2
elif name == "dumpsys":
    cmd=a[1] if a and a[0] == "deviceidle" and len(a)>1 else (a[0] if a else "dump")
    if cmd == "whitelist":
        if d.get("gms",True): print("system,com.google.android.gms,10012")
        print("system-excidle,com.google.android.gms,10012")
        if d.get("user",False): print("user,com.google.android.gms,10012")
        if len(a)>2 and a[2].startswith("-"): d["user"]=False
        elif len(a)>2 and a[2].startswith("+"): d["user"]=True
    elif cmd == "help": print("sys-whitelist" if d.get("supported",True) else "whitelist")
    elif cmd == "sys-whitelist":
        if not d.get("supported",True): rc=1
        elif a[2].startswith("-"): d["gms"]=False
        else: d["gms"]=True
    elif cmd == "package":
        print("Package [com.google.android.gms]")
        for u in d.get("users", [0]):
            print(f"User {u}:")
            print("  enabledComponents:")
            print("  disabledComponents:")
            for component, state in d.get("components", {}).items():
                owner, name = component.split(":",1)
                if int(owner) == u and state in ("enabled", "disabled"):
                    group="enabled" if state == "enabled" else "disabled"
                    print(f"    {group}Components:")
                    print(f"      {name}")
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
        for name in ("settings", "device_config", "dumpsys", "id", "pm"):
            path = bindir / name
            path.write_text(MOCK)
            path.chmod(0o755)
        db = base / "android.json"
        env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", MOCK_DB=str(db))

        def reset(constants="null", **kwargs):
            shutil.rmtree(module / "state", ignore_errors=True)
            data = dict(constants=constants, gms=True, user=False, users=[0], components={}, device_config={})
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
        assert "inactive_to=30000" in applied and "max_idle_to=21600000" in applied
        assert "light_idle_maintenance_max_budget=30000" in applied
        assert "light_idle_to_initial_flex=10000" in applied
        assert read()["device_config"]["inactive_to"] == "30000"
        assert read()["device_config"]["light_idle_to_initial_flex"] == "10000"
        assert read()["device_config"]["idle_factor"] == "3"
        assert read()["gms"] is False and read()["components"][
            "0:com.google.android.gms.auth.managed.admin.DeviceAdminReceiver"] == "disabled"
        assert (module / "state/original").read_text().strip() == "null"
        run()  # Repeated manual Actions must not overwrite the original backup.
        assert (module / "state/original").read_text().strip() == "null"
        assert "Profile: applied" in run("action.sh", "status").stdout
        assert "GMS Doze: no full system/user exemption" in run("action.sh", "status").stdout
        assert "battery-saver-only exemption" in run("action.sh", "status").stdout
        run("uninstall.sh")
        assert read()["constants"] == "null" and read()["gms"] is True
        assert read()["components"] == {}
        assert read()["device_config"] == {}

        original = "idle_to=3600000,inactive_to=999,custom_key=42,light_after_inactive_to=111"
        reset(original, gms=False)
        run()
        assert read()["constants"].startswith("custom_key=42,")
        run("action.sh", "restore")
        assert read()["constants"] == original and read()["gms"] is False

        reset(user=True)
        run()
        assert read()["gms"] is False and read()["user"] is False
        assert (module / "state/gms-user").exists()
        assert "no full system/user exemption" in run("action.sh", "status").stdout
        run("uninstall.sh")
        assert read()["user"] is True and read()["gms"] is True

        # Existing DeviceConfig values for tuned keys are restored; unrelated keys survive.
        reset(constants="custom_key=7", device_config={"idle_to":"12345", "custom":"keep"})
        run()
        assert read()["device_config"]["custom"] == "keep"
        run("action.sh", "restore")
        assert read()["device_config"] == {"idle_to":"12345", "custom":"keep"}

        # A post-apply DeviceConfig edit is left untouched and retains its snapshot.
        reset()
        run()
        data=read(); data["device_config"]["inactive_to"]="45000"; db.write_text(json.dumps(data))
        result=run("action.sh", "restore", success=False)
        assert result.returncode != 0 and read()["device_config"]["inactive_to"] == "45000"
        assert (module / "state/device-config-original-inactive_to").exists()
        data=read(); data["device_config"].pop("inactive_to"); db.write_text(json.dumps(data))
        run("action.sh", "restore")
        assert not (module / "state/device-config-original-inactive_to").exists()

        reset(supported=False)
        run(success=False)
        assert read().get("gms", True) and not (module / "state/gms-system").exists()
        assert "full system exemption STILL PRESENT" in run("action.sh", "status").stdout

        # GMS-only Action changes the allowlist, but not global Doze timers.
        reset(constants="custom_key=7")
        before = read()["constants"]
        assert "Removed full GMS system/user" in run("action.sh", "gms").stdout
        assert read()["constants"] == before and read()["gms"] is False
        run("uninstall.sh")
        assert read()["constants"] == before and read()["gms"] is True

        reset(constants="custom_key=7", user=True)
        before = read()["constants"]
        result = run("action.sh", "gms")
        assert "Removed full GMS system/user" in result.stdout
        assert read()["constants"] == before and read()["user"] is False
        run("uninstall.sh")
        assert read()["user"] is True and read()["constants"] == before

        # Component Action covers every installed Android user and preserves
        # components that were already disabled before VoidDoze ran.
        reset(users=[0,10], components={
            "0:com.google.android.gms.auth.managed.admin.DeviceAdminReceiver":"disabled"})
        run("action.sh", "components")
        states=read()["components"]
        assert states["0:com.google.android.gms.auth.managed.admin.DeviceAdminReceiver"] == "disabled"
        assert states["0:com.google.android.gms.mdm.receivers.MdmDeviceAdminReceiver"] == "disabled"
        assert states["10:com.google.android.gms.auth.managed.admin.DeviceAdminReceiver"] == "disabled"
        run("action.sh", "restore")
        states=read()["components"]
        assert states["0:com.google.android.gms.auth.managed.admin.DeviceAdminReceiver"] == "disabled"
        assert "0:com.google.android.gms.mdm.receivers.MdmDeviceAdminReceiver" not in states
        assert "10:com.google.android.gms.auth.managed.admin.DeviceAdminReceiver" not in states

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
        root=base / "system-root"
        xml_dir=root / "system/etc/sysconfig"
        xml_dir.mkdir(parents=True)
        xml_source=xml_dir / "gms.xml"
        xml_source.write_text('''<?xml version="1.0"?>\n<config>\n  <!-- keep this comment -->\n  <allow-in-power-save package="com.google.android.gms"/>\n  <allow-in-power-save-except-idle package='com.google.android.gms'/>\n  <allow-in-data-usage-save package="com.google.android.gms"></allow-in-data-usage-save>\n  <allow-unthrottled-location package="com.google.android.gms" />\n  <allow-ignore-location-settings package="com.google.android.gms"/>\n  <allow-in-power-save package="com.example.other"/>\n</config>\n''')
        install = f'''
ui_print() {{ printf '%s\\n' "$1"; }}
abort() {{ printf '%s\\n' "$1"; exit 1; }}
set_perm() {{ :; }}
set_perm_recursive() {{ :; }}
MODPATH='{module}'
API=35
BOOTMODE=true
XML_ROOT='{root}'
. "$MODPATH/customize.sh"
'''
        result = subprocess.run([BUSYBOX, "ash", "-c", install], env=env, capture_output=True)
        assert result.returncode == 0, result.stderr
        assert not (module / "skip_mount").exists()
        patched=(module / "system/etc/sysconfig/gms.xml").read_text()
        assert "com.google.android.gms" not in patched
        assert "com.example.other" in patched and "keep this comment" in patched
        assert (module / "xml-original/system/etc/sysconfig/gms.xml").read_text() == xml_source.read_text()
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
        assert not any(name.startswith(("system/", "xml-original/", ".git/", "state/")) for name in zipped.namelist())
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
    print("PASS: manual Action, aggressive idle timers, XML overlays, component/allowlist rollback, no boot hooks, installer and reproducible ZIP.")


if __name__ == "__main__":
    main()
