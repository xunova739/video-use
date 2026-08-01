#!/usr/bin/env python3
"""Safe Eagle inventory, folder setup, imports, metadata updates, and duplicate checks."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


DEFAULT_API = "http://localhost:41595"
FOLDER_PATHS = (
    "00-收件箱",
    "10-学习与参考",
    "10-学习与参考/镜头库课程",
    "20-原始素材",
    "20-原始素材/视频",
    "20-原始素材/音频",
    "20-原始素材/字幕与文本",
    "30-镜头候选",
    "30-镜头候选/待拆解",
    "30-镜头候选/待评分",
    "30-镜头候选/高复刻价值",
    "40-可复用镜头",
    "40-可复用镜头/已复刻组件",
    "40-可复用镜头/镜头卡",
    "40-可复用镜头/预览样片",
    "90-归档",
)
MANAGED_TAG_PREFIXES = (
    "资产类型/",
    "内容形态/",
    "镜头功能/",
    "能量/",
    "状态/",
    "来源/",
    "主题/",
    "用途/",
    "作品属性/",
)
IMPORT_ITEM_FIELDS = (
    "path",
    "name",
    "website",
    "annotation",
    "tags",
    "star",
    "modificationTime",
)
MEDIA_EXTENSIONS = {
    ".aac",
    ".avi",
    ".flac",
    ".m4a",
    ".m4v",
    ".mkv",
    ".mov",
    ".mp3",
    ".mp4",
    ".ogg",
    ".wav",
    ".webm",
}
ANNOTATION_START = "[eagle-shot-library]"
ANNOTATION_END = "[/eagle-shot-library]"


class EagleAPI:
    def __init__(self, base_url: str = DEFAULT_API) -> None:
        self.base_url = base_url.rstrip("/")

    def request(
        self, method: str, endpoint: str, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        data = json.dumps(payload, ensure_ascii=False).encode() if payload else None
        request = urllib.request.Request(
            f"{self.base_url}{endpoint}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                result = json.load(response)
        except (urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError(
                "无法连接 Eagle 本地 API。请打开 Eagle，并确认当前库正确。"
            ) from exc
        if result.get("status") != "success":
            raise RuntimeError(f"Eagle API 失败: {result}")
        return result

    def library_info(self) -> dict[str, Any]:
        return self.request("GET", "/api/library/info")["data"]

    def list_items(self) -> list[dict[str, Any]]:
        return self.request("GET", "/api/item/list?limit=10000")["data"]

    def item_info(self, item_id: str) -> dict[str, Any]:
        return self.request("GET", f"/api/item/info?id={item_id}")["data"]

    def list_folders(self) -> list[dict[str, Any]]:
        return self.request("GET", "/api/folder/list")["data"]

    def create_folder(self, name: str, parent: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"folderName": name}
        if parent:
            payload["parent"] = parent
        return self.request("POST", "/api/folder/create", payload)["data"]

    def update_item(
        self,
        item_id: str,
        *,
        tags: list[str] | None = None,
        annotation: str | None = None,
        star: int | None = None,
    ) -> None:
        payload: dict[str, Any] = {"id": item_id}
        if tags is not None:
            payload["tags"] = tags
        if annotation is not None:
            payload["annotation"] = annotation
        if star is not None:
            payload["star"] = star
        self.request("POST", "/api/item/update", payload)

    def add_from_paths(
        self, items: list[dict[str, Any]], folder_id: str | None = None
    ) -> list[str]:
        payload: dict[str, Any] = {"items": items}
        if folder_id:
            payload["folderId"] = folder_id
        data = self.request("POST", "/api/item/addFromPaths", payload)["data"]
        if not isinstance(data, list) or not all(isinstance(item_id, str) for item_id in data):
            raise RuntimeError(f"Eagle 导入返回了无法识别的 item ID: {data!r}")
        return data

    def add_from_path(
        self, item: dict[str, Any], folder_id: str | None = None
    ) -> str:
        # Apply the rating only after the background importer has created the item,
        # so the final metadata check observes one settled record.
        payload = {key: value for key, value in item.items() if key != "star"}
        if folder_id:
            payload["folderId"] = folder_id
        data = self.request("POST", "/api/item/addFromPath", payload)["data"]
        if not isinstance(data, str):
            raise RuntimeError(f"Eagle 导入返回了无法识别的 item ID: {data!r}")
        return data


def hash_file(path: Path, block_size: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(block_size), b""):
            digest.update(block)
    return digest.hexdigest()


def flatten_folders(
    folders: list[dict[str, Any]], prefix: str = ""
) -> dict[str, dict[str, Any]]:
    flattened: dict[str, dict[str, Any]] = {}
    for folder in folders:
        path = f"{prefix}/{folder['name']}" if prefix else folder["name"]
        flattened[path] = folder
        flattened.update(flatten_folders(folder.get("children", []), path))
    return flattened


def media_path_for_item(library_path: Path, item: dict[str, Any]) -> Path:
    info_dir = library_path / "images" / f"{item['id']}.info"
    expected = info_dir / f"{item['name']}.{item['ext']}"
    if expected.is_file():
        return expected
    candidates = [
        path
        for path in info_dir.iterdir()
        if path.is_file()
        and not path.name.startswith("._")
        and path.name != "metadata.json"
        and path.suffix.lower() == f".{item['ext'].lower()}"
    ]
    if len(candidates) != 1:
        raise RuntimeError(f"无法唯一定位 Eagle 媒体文件: {info_dir}")
    return candidates[0]


def probe_media(path: Path) -> dict[str, Any]:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size",
            "-of",
            "json",
            str(path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    return {
        "ok": result.returncode == 0,
        "returncode": result.returncode,
        "data": json.loads(result.stdout) if result.stdout.strip() else None,
        "error": result.stderr.strip(),
    }


def safe_trash_destination(source: Path) -> Path:
    trash = Path.home() / ".Trash"
    candidate = trash / source.name
    counter = 1
    while candidate.exists():
        candidate = trash / f"{source.stem}-{counter}{source.suffix}"
        counter += 1
    return candidate


def validate_source_outside_library(
    source: Path, eagle_path: Path, library_root: Path
) -> None:
    if source == eagle_path or source.is_relative_to(library_root):
        raise RuntimeError(
            "拒绝处理 Eagle 库内文件：待清理源文件必须位于当前 .library 之外。"
        )


def merge_managed_tags(current: list[str], desired: list[str]) -> list[str]:
    desired_prefixes = {
        prefix
        for prefix in MANAGED_TAG_PREFIXES
        if any(tag.startswith(prefix) for tag in desired)
    }
    preserved = [
        tag
        for tag in current
        if not any(tag.startswith(prefix) for prefix in desired_prefixes)
    ]
    return list(dict.fromkeys([*preserved, *desired]))


def merge_managed_annotation(current: str, desired: str) -> str:
    managed_block = f"{ANNOTATION_START}\n{desired}\n{ANNOTATION_END}"
    start = current.find(ANNOTATION_START)
    end = current.find(ANNOTATION_END)
    if start >= 0 and end >= start:
        end += len(ANNOTATION_END)
        return f"{current[:start]}{managed_block}{current[end:]}".strip()
    if not current.strip():
        return managed_block
    return f"{current.rstrip()}\n\n{managed_block}"


def ensure_folders(api: EagleAPI, apply: bool) -> list[dict[str, str]]:
    folders = flatten_folders(api.list_folders())
    if not apply:
        return [{"path": path, "id": ""} for path in FOLDER_PATHS if path not in folders]

    created: list[dict[str, str]] = []
    for path in FOLDER_PATHS:
        if path in folders:
            continue
        parts = path.split("/")
        parent_path = "/".join(parts[:-1])
        parent_id = folders[parent_path]["id"] if parent_path else None
        folder = api.create_folder(parts[-1], parent_id)
        normalized: dict[str, Any] = (
            dict(folder) if isinstance(folder, dict) else {"id": str(folder)}
        )
        normalized.setdefault("name", parts[-1])
        normalized.setdefault("children", [])
        folders[path] = normalized
        created.append({"path": path, "id": normalized["id"]})
    return created


def resolve_import_folder(
    api: EagleAPI, manifest: dict[str, Any]
) -> tuple[str | None, str | None]:
    folder_id = manifest.get("folder_id") or manifest.get("folderId")
    folder_path = manifest.get("folder_path")
    if folder_id and folder_path:
        raise RuntimeError("导入清单不能同时设置 folder_id 和 folder_path。")
    folders = flatten_folders(api.list_folders())
    if folder_id:
        if str(folder_id) not in {str(folder["id"]) for folder in folders.values()}:
            raise RuntimeError(f"Eagle folder ID 不存在: {folder_id}")
        return str(folder_id), None
    if not folder_path:
        raise RuntimeError(
            "导入清单必须设置 folder_path；未知素材使用 00-收件箱。"
        )

    folder = folders.get(str(folder_path))
    if not folder:
        raise RuntimeError(
            f"Eagle 目录不存在: {folder_path}。先运行 bootstrap-folders。"
        )
    return str(folder["id"]), str(folder_path)


def prepare_import_items(
    manifest: dict[str, Any], library_root: Path
) -> list[dict[str, Any]]:
    library_root = library_root.resolve()
    raw_items = manifest.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        raise RuntimeError("导入清单必须包含非空 items 数组。")

    prepared: list[dict[str, Any]] = []
    for index, raw in enumerate(raw_items):
        if not isinstance(raw, dict):
            raise RuntimeError(f"items[{index}] 必须是对象。")
        source_value = raw.get("path")
        name = raw.get("name")
        if not isinstance(source_value, str) or not source_value:
            raise RuntimeError(f"items[{index}].path 必须是绝对文件路径。")
        if not isinstance(name, str) or not name.strip():
            raise RuntimeError(f"items[{index}].name 不能为空。")

        source_input = Path(source_value).expanduser()
        if not source_input.is_absolute():
            raise RuntimeError(f"items[{index}].path 必须是绝对文件路径。")
        source = source_input.resolve()
        if not source.is_file():
            raise RuntimeError(f"待导入文件不存在: {source}")
        if source.is_relative_to(library_root):
            raise RuntimeError(f"拒绝重新导入 Eagle 库内文件: {source}")

        tags = raw.get("tags")
        if tags is not None and (
            not isinstance(tags, list)
            or not all(isinstance(tag, str) and tag for tag in tags)
        ):
            raise RuntimeError(f"items[{index}].tags 必须是非空字符串数组。")
        annotation = raw.get("annotation")
        if annotation is not None and not isinstance(annotation, str):
            raise RuntimeError(f"items[{index}].annotation 必须是字符串。")
        website = raw.get("website")
        if website is not None and not isinstance(website, str):
            raise RuntimeError(f"items[{index}].website 必须是字符串。")
        star = raw.get("star")
        if star is not None and (not isinstance(star, int) or not 1 <= star <= 5):
            raise RuntimeError(f"items[{index}].star 必须是 1–5 的整数。")
        modification_time = raw.get("modificationTime")
        if modification_time is not None and not isinstance(modification_time, int):
            raise RuntimeError(
                f"items[{index}].modificationTime 必须是毫秒整数。"
            )

        item = {
            key: raw[key]
            for key in IMPORT_ITEM_FIELDS
            if key in raw and raw[key] is not None
        }
        item["path"] = str(source)
        item["name"] = name.strip()
        prepared.append(item)
    return prepared


def wait_for_imported_item(
    api: EagleAPI,
    library_root: Path,
    item_id: str,
    attempts: int = 40,
    delay_seconds: float = 0.2,
    max_delay_seconds: float = 1.0,
    backoff_factor: float = 1.5,
) -> tuple[dict[str, Any], Path]:
    last_error: Exception | None = None
    current_delay = delay_seconds
    for attempt in range(attempts):
        try:
            item = api.item_info(item_id)
            media_path = media_path_for_item(library_root, item)
            return item, media_path
        except (OSError, RuntimeError, KeyError) as exc:
            last_error = exc
            if attempt + 1 < attempts:
                time.sleep(current_delay)
                current_delay = min(
                    max_delay_seconds,
                    current_delay * backoff_factor,
                )
    raise RuntimeError(f"Eagle 导入后无法定位媒体副本 {item_id}: {last_error}")


def verify_imported_copy(
    api: EagleAPI,
    library_root: Path,
    source: Path,
    item_id: str,
    expected_folder_id: str | None,
    expected_item: dict[str, Any] | None = None,
) -> dict[str, Any]:
    item, eagle_path = wait_for_imported_item(api, library_root, item_id)
    expected = expected_item or {}
    probe_required = source.suffix.lower() in MEDIA_EXTENSIONS
    source_probe = probe_media(source) if probe_required else {"ok": True}
    eagle_probe = probe_media(eagle_path) if probe_required else {"ok": True}
    source_hash = hash_file(source)
    eagle_hash = hash_file(eagle_path)
    checks = {
        "item_exists": item.get("id") == item_id,
        "size_matches": (
            source.stat().st_size == eagle_path.stat().st_size == item.get("size")
        ),
        "sha256_matches": source_hash == eagle_hash,
        "source_probe_ok": source_probe["ok"],
        "eagle_probe_ok": eagle_probe["ok"],
        "folder_matches": (
            expected_folder_id is None
            or expected_folder_id in item.get("folders", [])
        ),
        "name_matches": (
            "name" not in expected or item.get("name") == expected["name"]
        ),
        "tags_match": (
            "tags" not in expected or item.get("tags", []) == expected["tags"]
        ),
        "annotation_matches": (
            "annotation" not in expected
            or item.get("annotation", "") == expected["annotation"]
        ),
        "star_matches": (
            "star" not in expected or item.get("star") == expected["star"]
        ),
        "website_matches": (
            "website" not in expected
            or item.get("url", "") == expected["website"]
        ),
    }
    return {
        "id": item_id,
        "source": str(source),
        "eagle_path": str(eagle_path),
        "source_sha256": source_hash,
        "eagle_sha256": eagle_hash,
        "checks": checks,
        "probe_required": probe_required,
        "verified": all(checks.values()),
    }


def submit_import_items(
    api: EagleAPI,
    library_root: Path,
    items: list[dict[str, Any]],
    folder_id: str | None,
) -> list[str]:
    if len(items) == 1:
        item = items[0]
        item_id = api.add_from_path(item, folder_id)
        if "star" in item:
            wait_for_imported_item(api, library_root, item_id)
            api.update_item(item_id, star=item["star"])
        return [item_id]
    return api.add_from_paths(items, folder_id)


def command_inventory(args: argparse.Namespace) -> int:
    api = EagleAPI(args.api)
    library = api.library_info()
    items = api.list_items()
    folders = flatten_folders(api.list_folders())
    summary = {
        "library": library["library"],
        "item_count": len(items),
        "folder_count": len(folders),
        "unfiled_count": sum(not item.get("folders") for item in items),
        "untagged_count": sum(not item.get("tags") for item in items),
        "items": [
            {
                key: item.get(key)
                for key in ("id", "name", "ext", "tags", "folders", "annotation", "star")
            }
            for item in items
        ],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def command_bootstrap(args: argparse.Namespace) -> int:
    api = EagleAPI(args.api)
    if not args.apply:
        missing = [entry["path"] for entry in ensure_folders(api, False)]
        print(json.dumps({"apply": False, "missing": missing}, ensure_ascii=False, indent=2))
        return 0

    created = ensure_folders(api, True)
    print(json.dumps({"apply": True, "created": created}, ensure_ascii=False, indent=2))
    return 0


def command_apply_manifest(args: argparse.Namespace) -> int:
    api = EagleAPI(args.api)
    manifest = json.loads(Path(args.manifest).read_text())
    updates: list[dict[str, Any]] = []
    for entry in manifest["items"]:
        current = api.item_info(entry["id"])
        desired_tags = entry.get("tags")
        tags = (
            merge_managed_tags(current.get("tags", []), desired_tags)
            if desired_tags is not None
            else None
        )
        desired_annotation = entry.get("annotation")
        replace_annotation = entry.get(
            "replace_annotation", manifest.get("replace_annotation", False)
        )
        annotation = None
        if desired_annotation is not None:
            annotation = (
                desired_annotation
                if replace_annotation
                else merge_managed_annotation(
                    current.get("annotation", ""), desired_annotation
                )
            )
        update = {
            "id": entry["id"],
            "tags": tags,
            "annotation": annotation,
            "star": entry.get("star"),
            "folder_path": entry.get("folder_path"),
            "replace_annotation": replace_annotation,
        }
        updates.append(update)
        if args.apply:
            api.update_item(
                entry["id"],
                tags=tags,
                annotation=annotation,
                star=entry.get("star"),
            )
    print(
        json.dumps(
            {
                "apply": args.apply,
                "updated": updates if args.apply else [],
                "planned": [] if args.apply else updates,
                "folder_assignment": "Use Eagle UI; public API cannot assign existing items.",
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def command_import_items(args: argparse.Namespace) -> int:
    api = EagleAPI(args.api)
    library = api.library_info()
    library_root = Path(library["library"]["path"]).resolve()
    manifest = json.loads(Path(args.manifest).read_text())
    folder_id, folder_path = resolve_import_folder(api, manifest)
    items = prepare_import_items(manifest, library_root)

    preflight: list[dict[str, Any]] = []
    for item in items:
        source = Path(item["path"])
        probe_required = source.suffix.lower() in MEDIA_EXTENSIONS
        probe = probe_media(source) if probe_required else {"ok": True}
        if not probe["ok"]:
            raise RuntimeError(
                f"待导入媒体无法通过 ffprobe: {source}: {probe['error']}"
            )
        preflight.append(
            {
                "path": str(source),
                "name": item["name"],
                "size": source.stat().st_size,
                "sha256": hash_file(source),
                "probe_required": probe_required,
                "probe": probe,
            }
        )

    if not args.apply:
        print(
            json.dumps(
                {
                    "apply": False,
                    "library": str(library_root),
                    "folder_id": folder_id,
                    "folder_path": folder_path,
                    "planned": preflight,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    item_ids = submit_import_items(api, library_root, items, folder_id)
    if len(item_ids) != len(items):
        raise RuntimeError(
            f"Eagle 返回 {len(item_ids)} 个 item ID，但清单包含 {len(items)} 项。"
        )
    verified = [
        verify_imported_copy(
            api,
            library_root,
            Path(item["path"]),
            item_id,
            folder_id,
            item,
        )
        for item, item_id in zip(items, item_ids)
    ]
    result = {
        "apply": True,
        "library": str(library_root),
        "folder_id": folder_id,
        "folder_path": folder_path,
        "item_ids": item_ids,
        "verified": verified,
        "all_verified": all(entry["verified"] for entry in verified),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["all_verified"]:
        raise RuntimeError("Eagle 导入已完成，但至少一个副本未通过验收。")
    return 0


def command_verify_duplicate(args: argparse.Namespace) -> int:
    api = EagleAPI(args.api)
    library = api.library_info()
    item = api.item_info(args.item_id)
    source = Path(args.source).expanduser().resolve()
    library_root = Path(library["library"]["path"]).resolve()
    eagle_path = media_path_for_item(library_root, item).resolve()
    validate_source_outside_library(source, eagle_path, library_root)
    source_probe = probe_media(source)
    eagle_probe = probe_media(eagle_path)
    source_hash = hash_file(source)
    eagle_hash = hash_file(eagle_path)
    checks = {
        "item_exists": item["id"] == args.item_id,
        "size_matches": source.stat().st_size == eagle_path.stat().st_size == item["size"],
        "sha256_matches": source_hash == eagle_hash,
        "source_probe_ok": source_probe["ok"],
        "eagle_probe_ok": eagle_probe["ok"],
    }
    safe_to_trash = all(checks.values())
    result: dict[str, Any] = {
        "source": str(source),
        "eagle_path": str(eagle_path),
        "source_sha256": source_hash,
        "eagle_sha256": eagle_hash,
        "checks": checks,
        "safe_to_trash": safe_to_trash,
        "trashed_to": None,
    }
    if args.trash_source:
        if not safe_to_trash:
            raise RuntimeError("校验未全部通过，拒绝移动源文件。")
        destination = safe_trash_destination(source)
        shutil.move(str(source), destination)
        result["trashed_to"] = str(destination)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default=DEFAULT_API, help="Eagle local API base URL")
    subparsers = parser.add_subparsers(dest="command", required=True)

    inventory = subparsers.add_parser("inventory")
    inventory.set_defaults(func=command_inventory)

    bootstrap = subparsers.add_parser("bootstrap-folders")
    bootstrap.add_argument("--apply", action="store_true")
    bootstrap.set_defaults(func=command_bootstrap)

    manifest = subparsers.add_parser("apply-manifest")
    manifest.add_argument("manifest")
    manifest.add_argument("--apply", action="store_true")
    manifest.set_defaults(func=command_apply_manifest)

    import_items = subparsers.add_parser("import-items")
    import_items.add_argument("manifest")
    import_items.add_argument("--apply", action="store_true")
    import_items.set_defaults(func=command_import_items)

    verify = subparsers.add_parser("verify-duplicate")
    verify.add_argument("--source", required=True)
    verify.add_argument("--item-id", required=True)
    verify.add_argument("--trash-source", action="store_true")
    verify.set_defaults(func=command_verify_duplicate)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        return args.func(args)
    except (OSError, RuntimeError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
