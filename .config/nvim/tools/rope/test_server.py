import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from lsprotocol import types

from server import move_module


class MoveModuleTest(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

        for package in ("src/old", "src/new"):
            path = self.root / package
            path.mkdir(parents=True)
            (path / "__init__.py").touch()

        self.source = self.root / "src/old/module.py"
        self.destination = self.root / "src/new"
        self.consumer = self.root / "src/main.py"

        self.source.write_text("from .other import value\n")
        self.source.with_name("other.py").write_text("value = 1\n")
        self.consumer.write_text("from old.module import value\n")

    def test_move_updates_imports_without_writing(self):
        result = move_module(self.root, self.source, self.destination)

        edits = {
            change.text_document.uri: change.edits[0].new_text
            for change in result.document_changes
            if isinstance(change, types.TextDocumentEdit)
        }
        self.assertEqual(edits[self.consumer.as_uri()], "from new.module import value\n")
        self.assertEqual(edits[self.source.as_uri()], "from old.other import value\n")

        rename = result.document_changes[-1]
        self.assertIsInstance(rename, types.RenameFile)
        self.assertEqual(rename.old_uri, self.source.as_uri())
        self.assertEqual(rename.new_uri, (self.destination / self.source.name).as_uri())

        self.assertTrue(self.source.exists())
        self.assertFalse((self.destination / self.source.name).exists())
        self.assertEqual(self.consumer.read_text(), "from old.module import value\n")

    def test_existing_destination_is_rejected(self):
        (self.destination / self.source.name).touch()
        with self.assertRaisesRegex(ValueError, "already exists"):
            move_module(self.root, self.source, self.destination)

    def test_non_package_destination_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "existing Python package"):
            move_module(self.root, self.source, self.root / "src")


if __name__ == "__main__":
    unittest.main()
