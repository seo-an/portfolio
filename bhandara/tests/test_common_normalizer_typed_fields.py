"""Mapping schema 1.1 of the standalone Common normalizer (synthetic data only)."""
from __future__ import annotations

import ast
import json
import tempfile
import unittest
from datetime import date, time
from pathlib import Path

from openpyxl import Workbook

from bhandara.common.module.normalizer import (
    NormalizerRunError, load_mapping, read_source, run_normalizer, transform,
)
from bhandara.common.module.normalizer.fields import convert_value
from bhandara.common.module.normalizer.paths import MODULE_DIR
from bhandara.common.validation.scalars import convert_scalar


class TypedMappingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def mapping(self, **overrides):
        data = {"schema_version": "1.1", "source_format": "csv",
                "fields": {"emp": "id"}}
        data.update(overrides)
        path = self.root / "mapping.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def run_csv(self, text, **overrides):
        source = self.root / "source.csv"
        source.write_text(text, encoding="utf-8")
        mapping = load_mapping(self.mapping(**overrides))
        return transform(read_source(source, mapping), mapping)

    def test_types_and_explicit_format_follow_the_declared_rules(self):
        accepted, issues = self.run_csv(
            "id,day,start,amt,n,flag\nE1,2026/11/12,08:15,\"1,234.50\",2.0,YES\n",
            fields={
                "emp": "id",
                "day": {"source": "day", "type": "date", "format": "%Y/%m/%d"},
                "start": {"source": "start", "type": "time"},
                "amt": {"source": "amt", "type": "decimal"},
                "n": {"source": "n", "type": "int"},
                "flag": {"source": "flag", "type": "bool"},
            })
        self.assertEqual(issues, [])
        self.assertEqual(accepted[0]["values"], {
            "emp": "E1", "day": "2026-11-12", "start": "08:15",
            "amt": "1234.50", "n": 2, "flag": True})

    def test_blank_is_missing_not_zero_or_empty_text(self):
        accepted, issues = self.run_csv(
            "id,amt,note\nE1,,  \n",
            fields={"emp": "id", "amt": {"source": "amt", "type": "decimal"},
                    "note": "note"})
        self.assertEqual(issues, [])
        self.assertIsNone(accepted[0]["values"]["amt"])
        self.assertIsNone(accepted[0]["values"]["note"])

    def test_invalid_value_rejects_row_without_leaking_the_cell(self):
        _, issues = self.run_csv(
            "id,amt\nE1,secret-9\n",
            fields={"emp": "id", "amt": {"source": "amt", "type": "decimal"}})
        self.assertEqual([i["code"] for i in issues], ["NORMALIZER_VALUE_INVALID"])
        self.assertEqual(issues[0]["fields"], ["amt"])
        self.assertNotIn("secret-9", json.dumps(issues))

    def test_default_and_value_map_are_applied_only_as_declared(self):
        accepted, issues = self.run_csv(
            "id,kind,site\nE1,A,\nE2,B,HQ\nE3,Z,HQ\n",
            fields={"emp": "id",
                    "kind": {"source": "kind", "value_map": {"A": "FULL", "B": "PART"}},
                    "site": {"source": "site", "default": "UNASSIGNED"}})
        self.assertEqual([a["values"]["kind"] for a in accepted], ["FULL", "PART"])
        self.assertEqual([a["values"]["site"] for a in accepted], ["UNASSIGNED", "HQ"])
        self.assertEqual([(i["code"], i["source_row"]) for i in issues],
                         [("NORMALIZER_VALUE_INVALID", 4)])

    def test_alias_list_takes_first_populated_and_rejects_conflicts(self):
        accepted, issues = self.run_csv(
            "id,alt\nE1,\n,E2\nE3,E4\nE5,E5\n",
            fields={"emp": {"source": ["id", "alt"]}})
        self.assertEqual([a["values"]["emp"] for a in accepted], ["E1", "E2", "E5"])
        self.assertEqual([(i["code"], i["source_row"]) for i in issues],
                         [("NORMALIZER_ALIAS_CONFLICT", 4)])

    def test_required_in_field_object_and_top_level_list(self):
        _, issues = self.run_csv(
            "id,a,b\nE1,,\n",
            fields={"emp": "id", "a": {"source": "a", "required": True}, "b": "b"},
            required=["b"])
        self.assertEqual(sorted(i["fields"][0] for i in issues), ["a", "b"])
        self.assertTrue(all(i["code"] == "NORMALIZER_REQUIRED_VALUE_MISSING"
                            for i in issues))

    def test_unique_by_rejects_duplicates_and_blank_keys(self):
        accepted, issues = self.run_csv(
            "id,day\nE1,d1\nE1,d2\n,d3\nE1,d1\n",
            fields={"emp": "id", "day": "day"}, unique_by=["emp", "day"])
        self.assertEqual([a["source_row"] for a in accepted], [2, 3])
        self.assertEqual([(i["code"], i["source_row"]) for i in issues], [
            ("NORMALIZER_UNIQUE_KEY_MISSING", 4), ("NORMALIZER_DUPLICATE_KEY", 5)])

    def test_missing_declared_column_stops_the_run(self):
        with self.assertRaisesRegex(NormalizerRunError, "missing declared source column"):
            self.run_csv("id\nE1\n", fields={"emp": "id", "x": {"source": ["nope", "no2"]}})

    def test_csv_delimiter_and_xlsx_header_row(self):
        accepted, _ = self.run_csv("id;n\nE1;3\n", delimiter=";",
                                   fields={"emp": "id", "n": {"source": "n", "type": "int"}})
        self.assertEqual(accepted[0]["values"]["n"], 3)
        book = Workbook()
        sheet = book.active
        sheet.append(["title row"])
        sheet.append(["id", "start"])
        sheet.append(["E1", time(8, 15)])
        target = self.root / "source.xlsx"
        book.save(target)
        mapping = load_mapping(self.mapping(
            source_format="xlsx", header_row=2,
            fields={"emp": "id", "start": {"source": "start", "type": "time"}}))
        accepted, issues = transform(read_source(target, mapping), mapping)
        self.assertEqual(issues, [])
        self.assertEqual(accepted[0], {"source_row": 3, "values": {"emp": "E1", "start": "08:15"}})

    def test_schema_1_0_stays_exact_and_rejects_1_1_options(self):
        old = {"schema_version": "1.0", "source_format": "csv", "fields": {"emp": "id"}}
        for key, value in (("delimiter", ";"), ("header_row", 2), ("unique_by", ["emp"])):
            with self.subTest(key=key):
                path = self.root / "old.json"
                path.write_text(json.dumps({**old, key: value}), encoding="utf-8")
                with self.assertRaisesRegex(NormalizerRunError, "requires mapping schema_version 1.1"):
                    load_mapping(path)
        path = self.root / "old.json"
        path.write_text(json.dumps({**old, "fields": {"emp": {"source": "id"}}}), encoding="utf-8")
        with self.assertRaises(NormalizerRunError):
            load_mapping(path)

    def test_invalid_rules_are_rejected_before_reading_the_source(self):
        bad = (
            {"emp": {"source": "id", "type": "float"}},
            {"emp": {"source": "id", "format": "%Y"}},
            {"emp": {"source": "id", "extra": 1}},
            {"emp": {"source": []}},
            {"emp": "id", "other": {"source": ["id", "x"]}},
            {"emp": {"source": "id", "value_map": {}}},
        )
        for fields in bad:
            with self.subTest(fields=fields):
                with self.assertRaises(NormalizerRunError):
                    load_mapping(self.mapping(fields=fields))
        for extra in ({"delimiter": ";;"}, {"header_row": 0}, {"header_row": True},
                      {"unique_by": ["nope"]}, {"unique_by": ["emp", "emp"]}):
            with self.subTest(extra=extra):
                with self.assertRaises(NormalizerRunError):
                    load_mapping(self.mapping(**extra))

    def test_end_to_end_run_publishes_typed_values_and_marks_not_approved(self):
        inputs = self.root / "common-normalizer" / "input"
        inputs.mkdir(parents=True)
        (inputs / "source.csv").write_text("id,amt\nE1,10\n", encoding="utf-8")
        (inputs / "mapping.json").write_text(json.dumps({
            "schema_version": "1.1", "source_format": "csv",
            "fields": {"emp": "id", "amt": {"source": "amt", "type": "int"}}}), encoding="utf-8")
        status, outputs = run_normalizer(self.root, run_id="typed")
        self.assertEqual(status, "PASS")
        result = json.loads(outputs["normalizer-result.json"].read_text(encoding="utf-8"))
        self.assertEqual(result["records"][0]["values"], {"emp": "E1", "amt": 10})
        self.assertFalse(result["approved"])
        self.assertFalse(result["finalizable"])


class ScalarParityTests(unittest.TestCase):
    def test_conversion_matches_common_scalars(self):
        cases = (
            ("  W1  ", "str", None), ("2026/11/12", "date", "%Y/%m/%d"),
            (date(2026, 11, 12), "date", None), ("08:15", "time", None),
            ("2026-11-12T08:15", "datetime", None), ("1,234.50", "decimal", None),
            ("2.0", "int", None), ("YES", "bool", None), ("false", "bool", None),
        )
        for value, kind, fmt in cases:
            with self.subTest(value=value, kind=kind):
                self.assertEqual(convert_value(value, kind=kind, fmt=fmt),
                                 convert_scalar(value, kind=kind, fmt=fmt))
        for value, kind in ((True, "int"), ("1.5", "int"), ("NaN", "decimal"),
                            ("08:15:30", "time"), ("maybe", "bool")):
            with self.subTest(value=value, kind=kind):
                with self.assertRaises(ValueError):
                    convert_value(value, kind=kind)
                with self.assertRaises(ValueError):
                    convert_scalar(value, kind=kind)

    def test_fields_module_stays_standalone(self):
        tree = ast.parse((MODULE_DIR / "fields.py").read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                self.assertFalse(node.module.startswith(("bhandara", "gearbox")), node.module)


if __name__ == "__main__":
    unittest.main()
