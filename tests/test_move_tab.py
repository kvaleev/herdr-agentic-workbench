"""python3 -m unittest discover tests"""
import copy
import importlib.machinery
import importlib.util
import os
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
loader = importlib.machinery.SourceFileLoader(
    "herdr_move_tab", os.path.join(ROOT, "move-tab", "mods", "move-tab", "herdr-move-tab"))
mt = importlib.util.module_from_spec(importlib.util.spec_from_loader("herdr_move_tab", loader))
loader.exec_module(mt)


def tab(i):
    return {"id": i, "name": i, "root": {"id": i, "type": "row", "children": [{"content": {"terminal": "x" + i}}]}}


DOC = {"spaces": [{"id": "a", "name": "A", "tabs": [tab("1"), tab("2")]},
                  {"id": "b", "name": "B", "tabs": [tab("3")], "later_field": 7}], "other": True}


class Core:
    def __init__(self, conflicts=0):
        self.doc, self.version, self.conflicts = copy.deepcopy(DOC), 5, conflicts

    def __call__(self, method, params):
        if method == "doc.get":
            return {"value": copy.deepcopy(self.doc), "version": self.version}
        if self.conflicts:
            # Someone else renamed a space between the read and the write.
            self.conflicts -= 1
            self.version += 1
            self.doc["spaces"][0]["name"] = "renamed"
        if params["version"] != self.version:
            raise mt.CoreError("conflict", "conflict")
        self.doc, self.version = params["value"], self.version + 1
        return {"version": self.version}


class MoveTab(unittest.TestCase):
    def ids(self, doc):
        return {s["id"]: [t["id"] for t in s["tabs"]] for s in doc["spaces"]}

    def test_moves_the_whole_tab_and_keeps_the_rest(self):
        core = Core()
        mt.move_tab("1", "b", call=core)
        self.assertEqual(self.ids(core.doc), {"a": ["2"], "b": ["3", "1"]})
        self.assertEqual(core.doc["spaces"][1]["tabs"][1], tab("1"))
        self.assertEqual((core.doc["other"], core.doc["spaces"][1]["later_field"]), (True, 7))

    def test_last_tab_closes_its_space(self):
        core = Core()
        mt.move_tab("3", "a", call=core)
        self.assertEqual(self.ids(core.doc), {"a": ["1", "2", "3"]})

    def test_conflict_reads_again_and_keeps_the_other_change(self):
        core = Core(conflicts=2)
        mt.move_tab("1", "b", call=core)
        self.assertEqual(core.doc["spaces"][0]["name"], "renamed")
        self.assertEqual(self.ids(core.doc), {"a": ["2"], "b": ["3", "1"]})

    def test_gives_up_without_a_change(self):
        core = Core(conflicts=99)
        with self.assertRaises(mt.CoreError):
            mt.move_tab("1", "b", call=core)
        self.assertEqual(self.ids(core.doc), self.ids(DOC))

    def test_refuses_unknown_ids_and_the_same_space(self):
        for args in (("9", "b"), ("1", "z"), ("1", "a")):
            core = Core()
            with self.assertRaises(ValueError):
                mt.move_tab(*args, call=core)
            self.assertEqual(core.doc, DOC)


if __name__ == "__main__":
    unittest.main()
