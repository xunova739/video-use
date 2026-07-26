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
            ["客户项目", "状态/待识别", "来源/旧来源"],
            ["状态/待拆解", "来源/本地导入"],
        )
        self.assertEqual(
            merged, ["客户项目", "状态/待拆解", "来源/本地导入"]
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


if __name__ == "__main__":
    unittest.main()
