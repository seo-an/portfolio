"""Dependency selection contract; no installation or real HR data."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import install


class BhandaraDependencySelectionTests(unittest.TestCase):
    def test_base_contains_only_shared_excel_packages(self):
        self.assertEqual(install.dependency_pins(()), {
            "python-calamine": "0.9.1", "openpyxl": "3.1.5",
        })

    def test_current_hr_tools_need_no_extra_packages(self):
        for tool in ("paid-time-off", "worktime", "payroll", "workflow"):
            with self.subTest(tool=tool):
                self.assertEqual(install.dependency_pins((tool,)),
                                 install.dependency_pins(()))

    def test_calendar_is_optional_and_legacy_full_matches_requirements(self):
        legacy = dict(line.strip().split("==", 1)
                      for line in (ROOT / "requirements.txt").read_text().splitlines()
                      if line.strip() and not line.lstrip().startswith("#"))
        self.assertEqual(install.dependency_pins(), legacy)
        self.assertEqual(install.dependency_pins(("calendar",)), legacy)

    def test_cli_checks_only_selected_packages(self):
        for args, extras in [
            (["--check"], None),
            (["--check", "--base"], ()),
            (["--check", "--extra", "paid-time-off", "--extra", "payroll"],
             ("paid-time-off", "payroll")),
        ]:
            with self.subTest(args=args), \
                    patch.object(install, "check_python", return_value=(True, "3.14.9")), \
                    patch.object(install, "check_packages", return_value=[]) as packages, \
                    patch.object(install, "check_isolated_imports", return_value=[]) as imports:
                self.assertEqual(install.main(args), 0)
                expected = install.dependency_pins(extras)
                packages.assert_called_once_with(expected)
                imports.assert_called_once_with(expected)

    def test_isolated_import_check_does_not_import_unselected_calendar(self):
        with patch.object(install.subprocess, "run") as run:
            run.return_value.returncode = 0
            self.assertEqual(install.check_isolated_imports(install.dependency_pins(())), [])
        code = run.call_args.args[0][-1]
        self.assertIn("import python_calamine", code)
        self.assertIn("import openpyxl", code)
        self.assertNotIn("korean_lunar_calendar", code)


if __name__ == "__main__":
    unittest.main()
