"""Apply canonical branding to desktop and localized Chrome extension metadata."""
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


def write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def update_locale(path, values):
    payload = json.loads(path.read_text(encoding="utf-8"))
    for key, message in values.items():
        entry = payload.setdefault(key, {})
        if not isinstance(entry, dict):
            raise ValueError(f"Invalid Chrome locale entry: {path}:{key}")
        entry["message"] = message
    write_json(path, payload)


def apply_brand(root=ROOT, name=None, build_number=None):
    config_path = root / "branding.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    product_name = valid_name(name or config["name"])
    english_name = valid_name(config.get("englishName") or "Zhixu AI")
    suffix = config.get("extensionSuffix") or "智能阅卷助手"
    config["name"] = product_name

    desktop_config = dict(config)
    write_json(root / "desktop" / "brand-config.json", desktop_config)

    package_path = root / "desktop" / "package.json"
    package = json.loads(package_path.read_text(encoding="utf-8"))
    nsis = package.setdefault("build", {}).setdefault("nsis", {})
    nsis["shortcutName"] = product_name
    nsis["uninstallDisplayName"] = product_name
    package["description"] = f"{product_name} 家庭学习管理平台桌面客户端"
    author_email = (config.get("supportEmail") or "support@aikstar.com").strip()
    package["author"] = f"{product_name} <{author_email}>"
    if not package.get("homepage"):
        package["homepage"] = (config.get("homepage") or "https://portal.aikstar.com").strip()
    linux_cfg = package.setdefault("build", {}).setdefault("linux", {})
    linux_cfg["maintainer"] = f"{product_name} <{author_email}>"
    package["copyright"] = f"Copyright © 2026 {product_name}"
    write_json(package_path, package)

    extension_root = root / "chrome-extension" / "ai-grading-extension"
    manifest_path = extension_root / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    # Keep Chrome's message placeholders so the browser can localize extension metadata.
    manifest["name"] = "__MSG_extName__"
    manifest["short_name"] = "__MSG_extShortName__"
    manifest["description"] = "__MSG_extDescription__"
    if build_number is not None:
        if build_number < 0:
            raise ValueError("Build number must be non-negative")
        parts = str(manifest["version"]).split(".")
        if len(parts) < 2:
            raise ValueError("Extension base version must have at least two components")
        manifest["version"] = f"{int(parts[0])}.{int(parts[1])}.{build_number}"
    write_json(manifest_path, manifest)

    update_locale(
        extension_root / "_locales" / "zh_CN" / "messages.json",
        {
            "extName": f"{product_name} {suffix}",
            "extShortName": product_name[:12],
            "extDescription": f"{product_name} 官方阅卷扩展；阅卷记录统一保存至 {product_name}。",
        },
    )
    update_locale(
        extension_root / "_locales" / "en" / "messages.json",
        {
            "extName": f"{english_name} Grading Assistant",
            "extShortName": english_name[:12],
            "extDescription": f"Official {english_name} grading extension. Grading records are securely synchronized with {english_name}.",
        },
    )

    readme_path = extension_root / "README.txt"
    if readme_path.exists():
        lines = readme_path.read_text(encoding="utf-8").splitlines()
        if lines:
            lines[0] = f"{product_name} {suffix} v{manifest['version']}"
        lines = [line.replace("知序 AI", product_name) for line in lines]
        readme_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("Applied brand configuration.")
    print(f"Chrome extension version: {manifest['version']}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default=None)
    parser.add_argument("--build-number", type=int, default=None)
    args = parser.parse_args()
    apply_brand(name=args.name, build_number=args.build_number)


if __name__ == "__main__":
    main()
