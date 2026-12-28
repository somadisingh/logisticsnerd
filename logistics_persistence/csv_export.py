"""CSV rendering for business-records tables.

Pure stdlib rendering so it can be unit-tested without a database. The
records service supplies field definitions (in position order) and the
presented records from ``list_records``; this module owns the wire format:
``id,archived,<field slugs...>``, CRLF line endings, ISO dates,
``true``/``false`` booleans, blank for missing values, and spreadsheet
formula-injection neutralisation for text cells. Numeric cells are never
prefixed, so negative quantities and money stay numeric.
"""
from __future__ import annotations

import csv
from datetime import date, datetime
import io
from typing import Any, Iterable, Mapping, Sequence

# Leading characters a spreadsheet may treat as the start of a formula.
_FORMULA_LEADERS = ("=", "+", "-", "@", "\t", "\r")


def _cell(value: Any, *, text: bool) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    rendered = value if isinstance(value, str) else str(value)
    if text and rendered.lstrip(" ")[:1] in _FORMULA_LEADERS:
        return "'" + rendered
    return rendered


def render_records_csv(fields: Sequence[Mapping[str, Any]],
                       records: Iterable[Mapping[str, Any]]) -> str:
    """Render presented records (``{id, archived, values}``) as CSV text."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(["id", "archived"] + [field["slug"] for field in fields])
    for record in records:
        values = record.get("values") or {}
        writer.writerow(
            [record["id"], _cell(record.get("archived", False), text=False)]
            + [_cell(values.get(field["slug"]), text=field.get("type") == "text")
               for field in fields])
    return buffer.getvalue()
