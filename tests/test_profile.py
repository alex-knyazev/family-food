from pathlib import Path
import tempfile
import unittest
import yaml
from scripts.profile import run


class ProfileTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "data"
        self.path = self.root / "family.yaml"

    def test_resume_and_finish(self):
        self.assertEqual(run(self.root)["revision"], 0)
        self.assertTrue((self.root / "plans").is_dir())
        self.assertFalse(yaml.safe_load(self.path.read_text())["members"])
        patch = dict(revision=0, changes={"members": {"p1": {"name": "А"}}}, next="Кто обедает дома?")
        run(self.root, "answer", patch)
        self.assertEqual(run(self.root)["next"], patch["next"])
        with self.assertRaises(ValueError):
            run(self.root, "answer", patch)
        run(self.root, "finish", dict(revision=1, changes={
            "members": {"p1": {"age": 25}}, "meal_planning": {"shared_menu": ["p1"]}}))
        self.assertEqual(run(self.root)["status"], "complete")
        self.assertEqual(yaml.safe_load(self.path.read_text())["members"]["p1"]["name"], "А")

    def test_existing(self):
        self.root.mkdir()
        self.path.write_text("members: {p1: {}}")
        self.assertEqual(run(self.root)["status"], "existing")
        self.assertEqual(self.path.read_text(), "members: {p1: {}}")

    def test_invalid(self):
        self.root.mkdir()
        self.path.write_text("members: [")
        with self.assertRaises(yaml.YAMLError):
            run(self.root)
        self.assertEqual(self.path.read_text(), "members: [")

    def test_unknown_member(self):
        run(self.root)
        with self.assertRaises(ValueError):
            run(self.root, "finish", dict(revision=0, changes={"meal_planning": {"shared_menu": ["p2"]}}))
        self.assertEqual(run(self.root)["revision"], 0)
