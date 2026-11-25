"""A CSV whose first row names the columns, such as an export of a collection's entries."""

import csv
import io
from collections.abc import Iterator

import frappe
from frappe import _

from builder_collections.imports.records import Column, ImportedRecord
from builder_collections.imports.sources.base import Source, read_uploaded_file

MAX_ROWS = 5000
# the columns an export adds, which no entry takes
EXPORT_COLUMNS = frozenset({"id", "created on", "created by", "last updated on", "last updated by"})


class CsvSource(Source):
	def __init__(self, content: str):
		super().__init__()
		self.header, *self.rows = list(csv.reader(io.StringIO(content))) or [[]]
		self.keys = [column.strip().lower() for column in self.header]
		if "title" not in self.keys:
			frappe.throw(_("The CSV needs a Title column."))
		if len(self.rows) > MAX_ROWS:
			frappe.throw(_("Import up to {0} rows at a time.").format(MAX_ROWS))

	@classmethod
	def from_config(cls, config: dict) -> "CsvSource":
		return cls(read_uploaded_file(config.get("file_url")).decode("utf-8-sig"))

	@property
	def columns(self) -> list[Column]:
		return [
			Column(name, name)
			for name, key in zip(self.header, self.keys, strict=True)
			if key not in EXPORT_COLUMNS and key not in ("title", "slug")
		]

	def get_records(self) -> Iterator[ImportedRecord]:
		names = {column.name for column in self.columns}
		for number, row in enumerate(self.rows, start=2):
			cells = dict(zip(self.keys, row, strict=False))
			if not cells.get("title", "").strip():
				self.failures.append(_("Row {0} has no title. Skipped.").format(number))
				continue
			values = {name: cell for name, cell in zip(self.header, row, strict=False) if name in names}
			yield ImportedRecord(title=cells["title"].strip(), values=values, slug=cells.get("slug") or None)
