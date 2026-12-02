"""Apply the canonical product display name to distributable clients."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def valid_name(value):
    value = (value or "").strip()
    if not 2 <= len(value) <= 40:
        raise ValueError("Brand name must contain 2-40 characters")
    if any(ord(c) < 32 or c in "<>\"'" for c in value):
        raise ValueError("Brand name contains unsupported characters")
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default=None)
    parser.add_argument("--build-number", type=int, default=None)
    args = parser.parse_args()

    config = json.loads((ROOT / "branding.json").read_text(encoding="utf-8"))
    name = valid_name(args.name or config["name"])
    config["name"] = name

    (ROOT / "desktop" / "brand-config.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    package_path = ROOT / "desktop" / "package.json"
    package = json.loads(package_path.read_text(encoding="utf-8"))
    nsis = package.setdefault("build", {}).setdefault("nsis", {})
    nsis["shortcutName"] = name
    nsis["uninstallDisplayName"] = name
    package["description"] = f"{name} 家庭学习管理平台桌面客户端"
    package["author"] = name
    package["copyright"] = f"Copyright © 2026 {name}"
    package_path.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    manifest_path = ROOT / "chrome-extension" / "ai-grading-extension" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    suffix = config.get("extensionSuffix") or "智能阅卷助手"
    manifest["name"] = f"{name} {suffix}"
    manifest["short_name"] = name[:12]
    manifest["description"] = f"{name} 官方阅卷扩展；阅卷记录统一保存至 {name}"
    if args.build_number is not None:
        parts = str(manifest["version"]).split(".")
        if len(parts) < 2:
            raise ValueError("Extension base version must have at least two components")
        manifest["version"] = f"{int(parts[0])}.{int(parts[1])}.{args.build_number}"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    readme_path = ROOT / "chrome-extension" / "ai-grading-extension" / "README.txt"
    if readme_path.exists():
        lines = readme_path.read_text(encoding="utf-8").splitlines()
        if lines:
            lines[0] = f"{name} {suffix} v{manifest['version']}"
        lines = [line.replace("知序 AI", name) for line in lines]
        readme_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("Applied brand configuration.")
    print(f"Chrome extension version: {manifest['version']}")


if __name__ == "__main__":
    main()
