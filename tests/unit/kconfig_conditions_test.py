"""Real Starlark condition programs, strict symbols and preliminary truth tables."""

import json
from pathlib import Path
import sys
import unittest

from esp_idf.private.runtime.kconfig_conditions import esp_idf_kconfig_matches
from esp_idf.private.runtime.build import esp_idf_active_nodes


class EspIdfKconfigConditionsTest(unittest.TestCase):
    def matches(self, name, values, preliminary=False):
        return esp_idf_kconfig_matches(self.programs[name], values, preliminary)

    def test_starlark_programs_round_trip_and_nested_boolean_selection(self):
        for values, expected in [
            ({"WIFI": True, "ETHERNET": False, "RECOVERY": False}, True),
            ({"WIFI": False, "ETHERNET": True, "RECOVERY": False}, True),
            ({"WIFI": False, "ETHERNET": False, "RECOVERY": False}, False),
            ({"WIFI": True, "ETHERNET": True, "RECOVERY": True}, False),
        ]:
            with self.subTest(values=values):
                self.assertIs(self.matches("transport", values), expected)
        self.assertTrue(self.matches("unconditional", {}))
        self.assertTrue(self.matches("empty_all", {}))
        self.assertFalse(self.matches("empty_any", {}))
        self.assertTrue(self.matches("negated_empty_any", {}))

    def test_equality_is_typed_and_never_uses_string_truthiness(self):
        self.assertTrue(self.matches("typed", {"BOOL": False, "NUMBER": 2, "TEXT": "n"}))
        self.assertFalse(self.matches("typed", {"BOOL": 0, "NUMBER": 2, "TEXT": "n"}))
        self.assertFalse(self.matches("typed", {"BOOL": False, "NUMBER": "2", "TEXT": "n"}))
        self.assertFalse(self.matches("typed", {"BOOL": False, "NUMBER": 2, "TEXT": False}))

    def test_unknowns_fail_even_when_another_operand_decides_the_result(self):
        for name, values in [("or", {"WIFI": True}), ("and", {"WIFI": False}), ("not", {})]:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Unknown Kconfig condition: ETHERNET"):
                self.matches(name, values)

    def test_preliminary_unknown_truth_tables_include_negation(self):
        for name, values, expected in [
            ("or", {"WIFI": True}, True),
            ("or", {"WIFI": False}, False),
            ("and", {"WIFI": False}, False),
            ("and", {"WIFI": True}, False),
            ("not", {}, False),
            ("not_and", {"WIFI": False}, True),
            ("not_and", {"WIFI": True}, False),
            ("not_or", {"WIFI": True}, False),
            ("not_or", {"WIFI": False}, False),
        ]:
            with self.subTest(name=name, values=values):
                self.assertIs(self.matches(name, values, True), expected)

    def test_inactive_parent_hides_unknowns_but_independent_paths_survive(self):
        nodes = {
            "root": dict(type="component", deps=["disabled", "shared"]),
            "disabled": dict(type="dependency_group", kconfig_conditions=self.programs["empty_any"], deps=["unknown"]),
            "unknown": dict(type="dependency_group", kconfig_conditions=self.programs["not"], deps=["shared", "missing"]),
            "shared": dict(type="component", deps=[]),
        }
        self.assertEqual(esp_idf_active_nodes(nodes, ["root"], {})[0], ["shared", "root"])

    def test_invalid_wire_programs_fail_without_partial_selection(self):
        bad = [
            {"schema": True, "program": [["all", 0]]},
            {"schema": 2, "program": [["all", 0]]},
            {"schema": 1, "program": []},
            {"schema": 1, "program": [["not"]]},
            {"schema": 1, "program": [["any", -1]]},
            {"schema": 1, "program": [["all", True]]},
            {"schema": 1, "program": [["equals", "BAD NAME", True]]},
            {"schema": 1, "program": [["equals", "NAME", []]]},
            {"schema": 1, "program": [["all", 0], ["all", 0]]},
            {"schema": 1, "program": [["all", 0]] * 4097},
        ]
        for expression in bad:
            with self.subTest(expression=str(expression)[:100]), self.assertRaises(ValueError):
                esp_idf_kconfig_matches([expression], {})


if __name__ == "__main__":
    EspIdfKconfigConditionsTest.programs = json.loads(Path(sys.argv.pop(1)).read_text())
    unittest.main()
