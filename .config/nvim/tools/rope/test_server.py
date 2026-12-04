import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from lsprotocol import types

from server import move_class, move_module, rename_symbol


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


class MoveClassTest(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.source = self.root / "models.py"
        self.destination = self.root / "entities.py"
        self.consumer = self.root / "main.py"

        self.source.write_text("class Animal:\n    pass\n")
        self.destination.touch()
        self.consumer.write_text("from models import Animal\n\nanimal = Animal()\n")

    def test_destination_must_exist(self):
        with self.assertRaisesRegex(ValueError, "existing Python module"):
            move_class(self.root, self.source, "Animal", self.root / "missing.py")

    def test_destination_must_be_different(self):
        with self.assertRaisesRegex(ValueError, "different module"):
            move_class(self.root, self.source, "Animal", self.source)

    def test_destination_name_conflict_is_rejected(self):
        self.destination.write_text("Animal = 1\n")

        with self.assertRaisesRegex(ValueError, "already defines this name"):
            move_class(self.root, self.source, "Animal", self.destination)

    def test_nested_class_is_rejected(self):
        self.source.write_text("class Outer:\n    class Animal:\n        pass\n")

        with self.assertRaisesRegex(ValueError, "top-level Python class"):
            move_class(self.root, self.source, "Animal", self.destination)

    def test_destination_outside_workspace_is_rejected(self):
        with self.assertRaises(ValueError):
            move_class(self.root, self.source, "Animal", self.root.parent / "other.py")

    def test_move_updates_imports(self):
        result = move_class(self.root, self.source, "Animal", self.destination)

        self.assertEqual(edited_contents(result), {
            self.source.as_uri(): "",
            self.destination.as_uri(): "class Animal:\n    pass\n",
            self.consumer.as_uri(): "import entities\nanimal = entities.Animal()\n",
        })

    def test_move_does_not_write_files(self):
        move_class(self.root, self.source, "Animal", self.destination)

        self.assertEqual({
            path.name: path.read_text()
            for path in (self.source, self.destination, self.consumer)
        }, {
            "models.py": "class Animal:\n    pass\n",
            "entities.py": "",
            "main.py": "from models import Animal\n\nanimal = Animal()\n",
        })

    def test_move_preserves_other_classes_and_imports_dependencies(self):
        self.source.write_text(
            "from pathlib import Path\n\n\n"
            "class Animal:\n    home = Path('.')\n\n\n"
            "class Plant:\n    pass\n"
        )

        result = move_class(self.root, self.source, "Animal", self.destination)

        self.assertEqual(edited_contents(result), {
            self.source.as_uri(): "class Plant:\n    pass\n",
            self.destination.as_uri():
                "from pathlib import Path\n\n\nclass Animal:\n    home = Path('.')\n",
            self.consumer.as_uri(): "import entities\nanimal = entities.Animal()\n",
        })

    def test_move_preserves_decorators_after_unicode(self):
        self.source.write_text(
            "from dataclasses import dataclass\n\n"
            "label = '🐍'\n\n\n"
            "@dataclass\nclass Animal:\n    name: str\n",
            encoding="utf-8",
        )

        result = move_class(self.root, self.source, "Animal", self.destination)

        self.assertEqual(
            edited_contents(result)[self.destination.as_uri()],
            "from dataclasses import dataclass\n\n\n"
            "@dataclass\nclass Animal:\n    name: str\n",
        )


class RenameSymbolTest(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.source = self.root / "models.py"
        self.consumer = self.root / "main.py"
        self.source.write_text("class Animal:\n    pass\n")
        self.consumer.write_text(
            "from models import Animal\n\nanimal = Animal()\n"
        )
        self.position = types.Position(0, 6)

    def test_invalid_identifier_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "valid Python identifier"):
            rename_symbol(self.root, self.source, self.position, "not a name")

    def test_keyword_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "valid Python identifier"):
            rename_symbol(self.root, self.source, self.position, "class")

    def test_rename_updates_definition_import_and_usage(self):
        result = rename_symbol(self.root, self.source, self.position, "Creature")

        self.assertEqual(edited_contents(result), {
            self.source.as_uri(): "class Creature:\n    pass\n",
            self.consumer.as_uri(): "from models import Creature\n\nanimal = Creature()\n",
        })

    def test_rename_from_imported_usage_updates_project(self):
        result = rename_symbol(
            self.root, self.consumer, types.Position(2, 10), "Creature"
        )

        self.assertEqual(edited_contents(result), {
            self.source.as_uri(): "class Creature:\n    pass\n",
            self.consumer.as_uri(): "from models import Creature\n\nanimal = Creature()\n",
        })

    def test_rename_updates_qualified_usages(self):
        self.consumer.write_text("import models\n\nanimal = models.Animal()\n")

        result = rename_symbol(self.root, self.source, self.position, "Creature")

        self.assertEqual(edited_contents(result), {
            self.source.as_uri(): "class Creature:\n    pass\n",
            self.consumer.as_uri(): "import models\n\nanimal = models.Creature()\n",
        })

    def test_rename_does_not_write_files(self):
        rename_symbol(self.root, self.source, self.position, "Creature")

        self.assertEqual(
            (self.source.read_text(), self.consumer.read_text()),
            ("class Animal:\n    pass\n", "from models import Animal\n\nanimal = Animal()\n"),
        )

    def test_rename_does_not_change_unrelated_symbols(self):
        unrelated = self.root / "unrelated.py"
        unrelated.write_text("class Animal:\n    pass\n")

        result = rename_symbol(self.root, self.source, self.position, "Creature")

        self.assertEqual(sorted(edited_contents(result)), sorted([
            self.source.as_uri(), self.consumer.as_uri(),
        ]))

    def test_rename_converts_utf16_position(self):
        self.consumer.write_text(
            "from models import Animal\n\nlabel = '🐍'; animal = Animal()\n",
            encoding="utf-8",
        )

        result = rename_symbol(
            self.root, self.consumer, types.Position(2, 23), "Creature"
        )

        self.assertEqual(edited_contents(result), {
            self.source.as_uri(): "class Creature:\n    pass\n",
            self.consumer.as_uri():
                "from models import Creature\n\nlabel = '🐍'; animal = Creature()\n",
        })


def edited_contents(edit):
    return {
        change.text_document.uri: change.edits[0].new_text
        for change in edit.document_changes
    }


if __name__ == "__main__":
    unittest.main()
