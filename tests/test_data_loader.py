"""Configuration contract checks using only the standard library."""

import copy
from contextlib import redirect_stderr, redirect_stdout
import io
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from backend import data_loader


class DataLoaderTests(unittest.TestCase):
    def setUp(self):
        self.data = copy.deepcopy(data_loader.load_game_data())

    def test_current_tables_valid_and_compatible(self):
        data_loader.validate_game_data(self.data)
        self.assertEqual(self.data["realms"]["凡人"]["id"], "mortal")
        self.assertEqual(self.data["spiritual_roots"]["未测"]["id"], "root_unmeasured")
        self.assertEqual(self.data["realms"]["凡人"]["next_realm"], "炼气一层")
        final = self.data["realms"]["炼气一层"]
        self.assertIsNone(final["next_realm"])
        self.assertEqual(final["planned_next_realm"], "炼气二层")

    def test_required_fields_cannot_be_missing(self):
        for table, label in (("realms", "凡人"), ("spiritual_roots", "未测")):
            for field in self.data[table][label]:
                with self.subTest(table=table, field=field):
                    broken = copy.deepcopy(self.data)
                    del broken[table][label][field]
                    with self.assertRaisesRegex(data_loader.DataValidationError, field):
                        data_loader.validate_game_data(broken)

    def test_numeric_fields_reject_invalid_values(self):
        for table, label, field, positive in (
            ("realms", "凡人", "max_hp", True),
            ("realms", "凡人", "max_mp", False),
            ("realms", "凡人", "cultivation_required", True),
            ("realms", "凡人", "base_cultivation_rate", False),
            ("spiritual_roots", "未测", "efficiency", False),
        ):
            values = [True, False, "1", None, -1, float("nan"), float("inf"), -float("inf"), 10 ** 1000]
            if positive:
                values.append(0)
            for value in values:
                with self.subTest(field=field, value=repr(value)):
                    broken = copy.deepcopy(self.data)
                    broken[table][label][field] = value
                    with self.assertRaisesRegex(data_loader.DataValidationError, field):
                        data_loader.validate_game_data(broken)

    def test_non_negative_fields_allow_zero(self):
        self.data["realms"]["凡人"]["base_cultivation_rate"] = 0
        self.data["spiritual_roots"]["未测"]["efficiency"] = 0
        data_loader.validate_game_data(self.data)

    def test_unique_and_valid_identifiers_and_orders(self):
        for field, values in (
            ("id", ["mortal", "", "中文", True, "Bad-id"]),
            ("order", [0, True, -1, 1.5, float("nan"), "1"]),
        ):
            for value in values:
                with self.subTest(field=field, value=value):
                    broken = copy.deepcopy(self.data)
                    broken["realms"]["炼气一层"][field] = value
                    with self.assertRaisesRegex(data_loader.DataValidationError, field):
                        data_loader.validate_game_data(broken)
        self.data["spiritual_roots"]["天灵根"]["id"] = "root_unmeasured"
        with self.assertRaisesRegex(data_loader.DataValidationError, "duplicate id"):
            data_loader.validate_game_data(self.data)

    def test_bad_references_and_non_ascending_progression(self):
        for target in ("不存在", "凡人", "", False, 1):
            with self.subTest(target=target):
                broken = copy.deepcopy(self.data)
                broken["realms"]["凡人"]["next_realm"] = target
                with self.assertRaisesRegex(data_loader.DataValidationError, "next_realm"):
                    data_loader.validate_game_data(broken)
        self.data["realms"]["炼气一层"].pop("planned_next_realm")
        self.data["realms"]["炼气一层"]["next_realm"] = "凡人"
        with self.assertRaisesRegex(data_loader.DataValidationError, "higher order"):
            data_loader.validate_game_data(self.data)

    def test_planned_label_does_not_allow_bad_reference(self):
        self.data["realms"]["炼气一层"]["next_realm"] = "炼气二层"
        with self.assertRaises(data_loader.DataValidationError):
            data_loader.validate_game_data(self.data)

    def test_planned_label_must_be_non_empty_text(self):
        for value in (None, True, "", "  "):
            with self.subTest(value=value):
                self.data["realms"]["炼气一层"]["planned_next_realm"] = value
                with self.assertRaisesRegex(data_loader.DataValidationError, "planned_next_realm"):
                    data_loader.validate_game_data(self.data)

    def test_invalid_tables_and_runtime_fallbacks(self):
        for name in ("realms", "spiritual_roots"):
            for value in (None, [], {}):
                broken = copy.deepcopy(self.data)
                broken[name] = value
                with self.assertRaisesRegex(data_loader.DataValidationError, name):
                    data_loader.validate_game_data(broken)
        for name, label in (("realms", "凡人"), ("spiritual_roots", "未测")):
            broken = copy.deepcopy(self.data)
            del broken[name][label]
            with self.assertRaisesRegex(data_loader.DataValidationError, "runtime fallback"):
                data_loader.validate_game_data(broken)
        with self.assertRaises(data_loader.DataValidationError):
            data_loader.validate_game_data([])

    def test_file_loading_reports_parse_and_file_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(data_loader, "DATA_DIR", Path(directory)):
                for content in ('{broken', '{"a": 1, "a": 2}', '\ufeff{}'):
                    Path(directory, "realms.json").write_text(content, encoding="utf-8")
                    with self.assertRaisesRegex(data_loader.DataValidationError, "realms.json"):
                        data_loader.load_game_data()
                Path(directory, "realms.json").unlink()
                with self.assertRaisesRegex(data_loader.DataValidationError, "realms.json"):
                    data_loader.load_game_data()

    def test_loading_runs_semantic_validation(self):
        self.data["realms"]["凡人"]["max_hp"] = -1
        with patch.object(data_loader, "load_json", side_effect=[self.data["realms"], self.data["spiritual_roots"]]):
            with self.assertRaisesRegex(data_loader.DataValidationError, "max_hp"):
                data_loader.load_game_data()

    def test_command_reports_failure_without_traceback(self):
        stream = io.StringIO()
        with patch.object(data_loader, "load_game_data", side_effect=data_loader.DataValidationError("realms: bad")):
            with redirect_stderr(stream):
                self.assertEqual(data_loader.main(), 1)
        self.assertIn("realms: bad", stream.getvalue())
        self.assertNotIn("Traceback", stream.getvalue())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(data_loader.main(), 0)


if __name__ == "__main__":
    unittest.main()
