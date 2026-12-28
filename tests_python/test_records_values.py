"""Blank optional text is stored as NULL, not as an empty string."""

import unittest

from logistics_persistence.errors import ValidationError
from logistics_persistence.records import _values


FIELDS = [
    {"slug": "name", "label": "Name", "type": "text", "required": True,
     "unique": False, "target_table": None, "min_value": None},
    {"slug": "email", "label": "Email", "type": "text", "required": False,
     "unique": True, "target_table": None, "min_value": None},
]


class _Result:
    def fetchall(self):
        return FIELDS


class _Conn:
    def execute(self, *args):
        return _Result()


TABLE = {"id": 1, "role": "custom"}


class BlankOptionalTextTests(unittest.TestCase):
    def test_whitespace_only_optional_text_is_none(self):
        values = _values(_Conn(), TABLE, {"name": "A", "email": "   "})
        self.assertIsNone(values["email"])

    def test_empty_optional_text_is_none(self):
        values = _values(_Conn(), TABLE, {"name": "A", "email": ""})
        self.assertIsNone(values["email"])

    def test_optional_text_is_stripped(self):
        values = _values(_Conn(), TABLE, {"name": "A", "email": " a@b.co "})
        self.assertEqual(values["email"], "a@b.co")

    def test_whitespace_only_required_text_still_raises(self):
        with self.assertRaises(ValidationError):
            _values(_Conn(), TABLE, {"name": "   ", "email": "a@b.co"})


if __name__ == "__main__":
    unittest.main()
