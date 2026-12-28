"""CSV export of a business-records table: quoting, typing, formula safety."""
import csv
import io
import unittest
from datetime import date

from logistics_persistence.csv_export import render_records_csv

FIELDS = [
    {"slug": "name", "label": "Name", "type": "text"},
    {"slug": "qty", "label": "Qty", "type": "integer"},
    {"slug": "price", "label": "Price", "type": "money"},
    {"slug": "active", "label": "Active", "type": "boolean"},
    {"slug": "since", "label": "Since", "type": "date"},
    {"slug": "note", "label": "Note", "type": "text"},
]


def rows(text):
    return list(csv.reader(io.StringIO(text)))


class RecordsCsvExportTests(unittest.TestCase):
    def test_header_is_id_archived_then_field_slugs_in_order(self):
        self.assertEqual(rows(render_records_csv(FIELDS, [])),
                         [["id", "archived", "name", "qty", "price", "active", "since", "note"]])

    def test_values_typed_and_missing_blank(self):
        out = render_records_csv(FIELDS, [
            {"id": 7, "archived": False, "values": {
                "name": "Ana, Inc.", "qty": -3, "price": 1250, "active": True,
                "since": date(2026, 1, 2), "note": None}},
            {"id": 8, "archived": True, "values": {"name": 'say "hi"\nbye'}},
        ])
        self.assertEqual(rows(out), [
            ["id", "archived", "name", "qty", "price", "active", "since", "note"],
            ["7", "false", "Ana, Inc.", "-3", "1250", "true", "2026-01-02", ""],
            ["8", "true", 'say "hi"\nbye', "", "", "", "", ""],
        ])

    def test_spreadsheet_formula_text_is_neutralised_but_numbers_are_not(self):
        out = render_records_csv(FIELDS, [
            {"id": 1, "archived": False, "values": {
                "name": "=HYPERLINK(\"http://x\")", "qty": -5, "note": "  +cmd"}},
            {"id": 2, "archived": False, "values": {"name": "@SUM(A1:A2)", "note": "-2+3"}},
        ])
        parsed = rows(out)
        self.assertEqual(parsed[1][2], "'=HYPERLINK(\"http://x\")")
        self.assertEqual(parsed[1][3], "-5")
        self.assertEqual(parsed[1][7], "'  +cmd")
        self.assertEqual(parsed[2][2], "'@SUM(A1:A2)")
        self.assertEqual(parsed[2][7], "'-2+3")

    def test_crlf_line_endings_for_spreadsheet_compatibility(self):
        self.assertTrue(render_records_csv(FIELDS, []).endswith("\r\n"))


if __name__ == "__main__":
    unittest.main()
