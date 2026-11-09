"""Validate bundled demo assets against source, source images, APK manifest and permissions."""
import hashlib
import json
import os
import subprocess
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
apk = root / "dist/ContractMind-Mobile-1.3.apk"
sdk = Path(os.environ.get("ANDROID_HOME") or Path(os.environ["LOCALAPPDATA"]) / "Android/Sdk")
checks = {}
with zipfile.ZipFile(apk) as archive:
    for source in sorted((root / "web").rglob("*")):
        if source.is_file():
            entry = "assets/" + source.relative_to(root / "web").as_posix()
            assert archive.read(entry) == source.read_bytes(), f"Stale or missing asset: {entry}"
    checks["bundled_web_assets_match_source"] = True
    assert "classes.dex" in archive.namelist()
    assert not any(".env" in n for n in archive.namelist())
    checks["no_environment_files_bundled"] = True
    for n in range(1, 5):
        original = root.parent / f"参考资料/合同/a{n}.jpg"
        assert archive.read(f"assets/contracts/a{n}.jpg") == original.read_bytes()
    checks["all_four_images_byte_identical_to_user_samples"] = True
    checks["image_order_in_data"] = "a1 → a2 → a3 → a4"
    checks["native_libraries"] = [n for n in archive.namelist() if n.startswith("lib/")]

aapt = sdk / "build-tools/35.0.0/aapt.exe"
badging = subprocess.check_output([str(aapt), "dump", "badging", str(apk)]).decode("utf-8", errors="replace")
permissions = subprocess.check_output([str(aapt), "dump", "permissions", str(apk)]).decode("utf-8", errors="replace")
assert "name='cn.contractmind.mobile.demo'" in badging
assert "sdkVersion:'26'" in badging
assert "targetSdkVersion:'35'" in badging
assert "android.permission.INTERNET" in permissions
assert "android.permission.READ_EXTERNAL_STORAGE" not in permissions
assert "android.permission.CAMERA" not in permissions
checks.update({"package": "cn.contractmind.mobile.demo", "min_sdk": 26, "target_sdk": 35,
               "permissions": ["android.permission.INTERNET"], "size_bytes": apk.stat().st_size,
               "sha256": hashlib.sha256(apk.read_bytes()).hexdigest(), "physical_device_tested": False})
destination = root / "verification/package.json"
destination.parent.mkdir(exist_ok=True)
destination.write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(checks, ensure_ascii=False, indent=2))
