import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


MODULE_PATH = Path(__file__).parents[1] / "scripts" / "eagle_library.py"
SPEC = importlib.util.spec_from_file_location("eagle_library", MODULE_PATH)
assert SPEC and SPEC.loader
eagle_library = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(eagle_library)


class EagleLibraryTests(unittest.TestCase):
    def test_hash_file_is_stable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.bin"
            path.write_bytes(b"shot-library")
            self.assertEqual(
                eagle_library.hash_file(path),
                "45ce867838bfe6a6fe0de6f6ee8d888aa7cbd935727b86e216d58b7c30cca3d7",
            )

    def test_flatten_folders_preserves_nested_paths(self):
        folders = [
            {
                "id": "root",
                "name": "20-原始素材",
                "children": [{"id": "video", "name": "视频", "children": []}],
            }
        ]
        flattened = eagle_library.flatten_folders(folders)
        self.assertEqual(flattened["20-原始素材"]["id"], "root")
        self.assertEqual(flattened["20-原始素材/视频"]["id"], "video")

    def test_merge_managed_tags_preserves_unrelated_tags(self):
        merged = eagle_library.merge_managed_tags(
            [
                "客户项目",
                "状态/待识别",
                "来源/旧来源",
                "作品属性/原始拍摄素材",
            ],
            [
                "状态/待拆解",
                "来源/本地导入",
                "作品属性/外部参考作品",
            ],
        )
        self.assertEqual(
            merged,
            [
                "客户项目",
                "状态/待拆解",
                "来源/本地导入",
                "作品属性/外部参考作品",
            ],
        )

    def test_merge_managed_annotation_preserves_user_note(self):
        merged = eagle_library.merge_managed_annotation("用户自己的备注", "自动分类备注")
        self.assertIn("用户自己的备注", merged)
        self.assertIn("[eagle-shot-library]\n自动分类备注", merged)

    def test_trash_destination_avoids_collision(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(eagle_library.Path, "home", return_value=Path(directory)):
                trash = Path(directory) / ".Trash"
                trash.mkdir()
                (trash / "clip.mp4").touch()
                result = eagle_library.safe_trash_destination(Path("/tmp/clip.mp4"))
                self.assertEqual(result.name, "clip-1.mp4")

    def test_rejects_eagle_managed_source(self):
        root = Path("/tmp/example.library")
        eagle_path = root / "images" / "ITEM.info" / "clip.mp4"
        with self.assertRaises(RuntimeError):
            eagle_library.validate_source_outside_library(
                eagle_path, eagle_path, root
            )
        with self.assertRaises(RuntimeError):
            eagle_library.validate_source_outside_library(
                root / "images" / "other.mp4", eagle_path, root
            )

    def test_ensure_folders_is_idempotent_and_parent_first(self):
        class FakeAPI:
            def __init__(self):
                self.folders = []
                self.created = []
                self.counter = 0

            def list_folders(self):
                return self.folders

            def create_folder(self, name, parent=None):
                self.counter += 1
                folder = {
                    "id": f"id-{self.counter}",
                    "name": name,
                    "children": [],
                }
                if parent is None:
                    self.folders.append(folder)
                else:
                    def attach(nodes):
                        for node in nodes:
                            if node["id"] == parent:
                                node["children"].append(folder)
                                return True
                            if attach(node.get("children", [])):
                                return True
                        return False

                    self.assertTrue(attach(self.folders))
                self.created.append((name, parent))
                return folder

            def assertTrue(self, value):
                if not value:
                    raise AssertionError("parent folder was not created first")

        api = FakeAPI()
        first = eagle_library.ensure_folders(api, True)
        second = eagle_library.ensure_folders(api, True)
        self.assertEqual(len(first), len(eagle_library.FOLDER_PATHS))
        self.assertEqual(second, [])
        self.assertIsNone(api.created[0][1])
        nested_index = eagle_library.FOLDER_PATHS.index(
            "10-学习与参考/镜头库课程"
        )
        self.assertIsNotNone(api.created[nested_index][1])

    def test_add_from_paths_uses_stable_api_contract(self):
        api = eagle_library.EagleAPI()
        with patch.object(
            api,
            "request",
            return_value={"status": "success", "data": ["ITEM-1"]},
        ) as request:
            result = api.add_from_paths(
                [{"path": "/tmp/clip.mp4", "name": "clip"}],
                "FOLDER-1",
            )
        self.assertEqual(result, ["ITEM-1"])
        request.assert_called_once_with(
            "POST",
            "/api/item/addFromPaths",
            {
                "items": [{"path": "/tmp/clip.mp4", "name": "clip"}],
                "folderId": "FOLDER-1",
            },
        )

    def test_add_from_path_uses_single_item_contract_and_defers_star(self):
        api = eagle_library.EagleAPI()
        with patch.object(
            api,
            "request",
            return_value={"status": "success", "data": "ITEM-1"},
        ) as request:
            result = api.add_from_path(
                {"path": "/tmp/clip.mp4", "name": "clip", "star": 5},
                "FOLDER-1",
            )
        self.assertEqual(result, "ITEM-1")
        request.assert_called_once_with(
            "POST",
            "/api/item/addFromPath",
            {
                "path": "/tmp/clip.mp4",
                "name": "clip",
                "folderId": "FOLDER-1",
            },
        )

    def test_submit_import_items_uses_single_endpoint_then_applies_star(self):
        class FakeAPI:
            def __init__(self):
                self.single_calls = []
                self.batch_calls = []
                self.updates = []

            def add_from_path(self, item, folder_id=None):
                self.single_calls.append((item, folder_id))
                return "ITEM-1"

            def add_from_paths(self, items, folder_id=None):
                self.batch_calls.append((items, folder_id))
                return ["BATCH-1"]

            def update_item(self, item_id, **fields):
                self.updates.append((item_id, fields))

        api = FakeAPI()
        item = {"path": "/tmp/clip.mp4", "name": "clip", "star": 5}
        with patch.object(
            eagle_library,
            "wait_for_imported_item",
            return_value=({"id": "ITEM-1"}, Path("/tmp/eagle-copy.mp4")),
        ) as wait:
            result = eagle_library.submit_import_items(
                api,
                Path("/tmp/example.library"),
                [item],
                "FOLDER-1",
            )

        self.assertEqual(result, ["ITEM-1"])
        self.assertEqual(api.single_calls, [(item, "FOLDER-1")])
        self.assertEqual(api.batch_calls, [])
        self.assertEqual(api.updates, [("ITEM-1", {"star": 5})])
        wait.assert_called_once_with(
            api, Path("/tmp/example.library"), "ITEM-1"
        )

    def test_submit_import_items_keeps_batch_endpoint_for_multiple_items(self):
        class FakeAPI:
            def add_from_paths(self, items, folder_id=None):
                self.called = (items, folder_id)
                return ["ITEM-1", "ITEM-2"]

        api = FakeAPI()
        items = [
            {"path": "/tmp/one.mp4", "name": "one"},
            {"path": "/tmp/two.mp4", "name": "two"},
        ]
        result = eagle_library.submit_import_items(
            api,
            Path("/tmp/example.library"),
            items,
            "FOLDER-1",
        )

        self.assertEqual(result, ["ITEM-1", "ITEM-2"])
        self.assertEqual(api.called, (items, "FOLDER-1"))

    def test_resolve_import_folder_uses_human_readable_path(self):
        class FakeAPI:
            def list_folders(self):
                return [
                    {
                        "id": "root",
                        "name": "30-镜头候选",
                        "children": [
                            {
                                "id": "target",
                                "name": "高复刻价值",
                                "children": [],
                            }
                        ],
                    }
                ]

        folder_id, folder_path = eagle_library.resolve_import_folder(
            FakeAPI(), {"folder_path": "30-镜头候选/高复刻价值"}
        )
        self.assertEqual(folder_id, "target")
        self.assertEqual(folder_path, "30-镜头候选/高复刻价值")

    def test_resolve_import_folder_requires_lifecycle_destination(self):
        class FakeAPI:
            def list_folders(self):
                return []

        with self.assertRaisesRegex(RuntimeError, "必须设置 folder_path"):
            eagle_library.resolve_import_folder(FakeAPI(), {})

    def test_prepare_import_items_validates_and_normalizes_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            library_root = root / "example.library"
            library_root.mkdir()
            source = root / "clip.mp4"
            source.write_bytes(b"video")
            items = eagle_library.prepare_import_items(
                {
                    "items": [
                        {
                            "path": str(source),
                            "name": "  reusable-shot  ",
                            "tags": ["资产类型/动效切片"],
                            "annotation": "source item: ITEM-0",
                            "star": 5,
                            "ignored": "not sent to Eagle",
                        }
                    ]
                },
                library_root,
            )
        self.assertEqual(
            items,
            [
                {
                    "path": str(source.resolve()),
                    "name": "reusable-shot",
                    "tags": ["资产类型/动效切片"],
                    "annotation": "source item: ITEM-0",
                    "star": 5,
                }
            ],
        )

    def test_prepare_import_items_rejects_library_managed_file(self):
        with tempfile.TemporaryDirectory() as directory:
            library_root = Path(directory) / "example.library"
            source = library_root / "images" / "ITEM.info" / "clip.mp4"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"video")
            with self.assertRaisesRegex(RuntimeError, "拒绝重新导入"):
                eagle_library.prepare_import_items(
                    {"items": [{"path": str(source), "name": "clip"}]},
                    library_root,
                )

    def test_prepare_import_items_rejects_relative_path(self):
        with self.assertRaisesRegex(RuntimeError, "必须是绝对文件路径"):
            eagle_library.prepare_import_items(
                {"items": [{"path": "clip.mp4", "name": "clip"}]},
                Path("/tmp/example.library"),
            )

    def test_verify_imported_non_media_copy_checks_hash_without_ffprobe(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            library_root = root / "example.library"
            source = root / "words.json"
            source.write_bytes(b'{"words":[]}')
            eagle_path = (
                library_root / "images" / "ITEM-1.info" / "words.json"
            )
            eagle_path.parent.mkdir(parents=True)
            eagle_path.write_bytes(source.read_bytes())

            class FakeAPI:
                def item_info(self, item_id):
                    return {
                        "id": item_id,
                        "name": "words",
                        "ext": "json",
                        "size": source.stat().st_size,
                        "folders": ["TEXT"],
                        "tags": ["资产类型/逐字稿"],
                        "annotation": "word timestamps",
                        "star": 4,
                        "url": "https://example.com/source",
                    }

            result = eagle_library.verify_imported_copy(
                FakeAPI(),
                library_root,
                source,
                "ITEM-1",
                "TEXT",
                {
                    "name": "words",
                    "tags": ["资产类型/逐字稿"],
                    "annotation": "word timestamps",
                    "star": 4,
                    "website": "https://example.com/source",
                },
            )
        self.assertTrue(result["verified"])
        self.assertFalse(result["probe_required"])
        self.assertTrue(result["checks"]["sha256_matches"])
        self.assertTrue(result["checks"]["tags_match"])
        self.assertTrue(result["checks"]["annotation_matches"])

    def test_wait_for_imported_item_retries_with_bounded_backoff(self):
        with tempfile.TemporaryDirectory() as directory:
            library_root = Path(directory) / "example.library"
            media_path = library_root / "images" / "ITEM-1.info" / "shot.jpg"

            class FakeAPI:
                def __init__(self):
                    self.calls = 0

                def item_info(self, item_id):
                    self.calls += 1
                    if self.calls < 4:
                        raise RuntimeError("Eagle is indexing")
                    media_path.parent.mkdir(parents=True)
                    media_path.write_bytes(b"image")
                    return {"id": item_id, "name": "shot", "ext": "jpg"}

            api = FakeAPI()
            with patch.object(eagle_library.time, "sleep") as sleep:
                item, result_path = eagle_library.wait_for_imported_item(
                    api,
                    library_root,
                    "ITEM-1",
                    attempts=5,
                    delay_seconds=0.1,
                    max_delay_seconds=0.25,
                    backoff_factor=2,
                )

        self.assertEqual(item["id"], "ITEM-1")
        self.assertEqual(result_path, media_path)
        self.assertEqual(api.calls, 4)
        self.assertEqual(
            [call.args[0] for call in sleep.call_args_list],
            [0.1, 0.2, 0.25],
        )


if __name__ == "__main__":
    unittest.main()
