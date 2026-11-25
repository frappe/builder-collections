"""Saves records as draft entries of an owned collection, through the Collections entry API.

An import checks before it starts: every required field gets a column or one value for all entries,
so a gap fails the import at once, not each entry in turn.
"""

import frappe
from frappe import _

from builder_collections.builder_collections.doctype.builder_collection_entry.builder_collection_entry import (
	new_entry,
)
from builder_collections.collections.registry import ENTRY_DOCTYPE
from builder_collections.imports.mapping import RECORD_FIELDS, can_fill, get_target_fields, suggest_field_map
from builder_collections.imports.records import Column, ImportedRecord
from builder_collections.imports.sources.base import split_list
from builder_collections.imports.values import ValueConverter, is_empty

SHOWN_NAMES = 3


class Importer:
	"""`field_map` is column to fieldname, and None picks one. `defaults` fill a field that a record leaves
	empty. `create_missing` are reference fields whose unknown names become new entries."""

	def __init__(
		self,
		collection,
		columns: list[Column],
		field_map: dict[str, str] | None = None,
		defaults: dict | None = None,
		create_missing: list[str] | None = None,
		update_existing: bool = False,
	):
		if collection.is_mapped:
			frappe.throw(_("{0} is mapped. Edit its records in Desk.").format(collection.label))
		self.collection = collection
		self.columns = {column.name: column for column in columns}
		self.fields = {field["fieldname"]: field for field in collection.fields}
		self.field_map = suggest_field_map(columns, collection.fields) if field_map is None else field_map
		self.defaults = {key: value for key, value in (defaults or {}).items() if not is_empty(value)}
		self.create_missing = set(create_missing or ())
		self.update_existing = update_existing
		self.values = ValueConverter(self.create_missing, collection.name)
		# entries whose references wait for records further on: (entry name, names by fieldname)
		self.pending: list[tuple[str, dict[str, list[str]]]] = []

	@property
	def failures(self) -> list[str]:
		return self.values.failures

	def assert_ready(self) -> None:
		if problems := self.get_problems():
			frappe.throw("\n".join(problems))

	def get_problems(self, preview: dict | None = None) -> list[str]:
		return [message for _fieldname, message in self.get_field_problems(preview)]

	def get_field_problems(self, preview: dict | None = None) -> list[tuple[str, str]]:
		"""Each problem with the field it is about, so the dialog shows it in that field's row. A preview,
		as `preview_source` gives it, also finds the names no entry has and the records a column leaves empty."""
		problems = [
			*self.get_map_problems(),
			*self.get_required_problems(),
			*self.get_create_problems(),
			*self.get_default_problems(),
		]
		if preview is not None:
			problems += self.get_unmatched_problems(preview)
			problems += self.get_gap_problems(preview)
		return problems

	def get_map_problems(self):
		for column, fieldname in self.field_map.items():
			field = self.fields.get(fieldname)
			if column not in self.columns:
				yield fieldname, _("The source has no column {0}.").format(column)
			elif not field or fieldname in RECORD_FIELDS:
				yield fieldname, _("{0} has no field {1}.").format(self.collection.label, fieldname)
			elif not can_fill(self.columns[column], field):
				label = self.columns[column].label
				yield (
					fieldname,
					_("{0} cannot fill {1}, a {2} field.").format(label, field["label"], field["fieldtype"]),
				)

	def get_required_problems(self):
		filled = {*self.field_map.values(), *self.defaults}
		for field in get_target_fields(self.fields.values()):
			if field["reqd"] and field["fieldname"] not in filled:
				message = _("{0} is required. Map a column, or set one value for all.")
				yield field["fieldname"], message.format(field["label"])

	def get_create_problems(self):
		for fieldname in self.create_missing:
			field = self.fields.get(fieldname) or {}
			if not field.get("links_to"):
				message = _("{0} is not a reference. The import cannot create entries for it.")
				yield fieldname, message.format(field.get("label") or fieldname)
			elif not (target := self.values.get_target(field)).can_create:
				message = _("{0} entries need more than a title. The import cannot create them.")
				yield fieldname, message.format(target.label)

	def get_default_problems(self):
		"""A reference's value for every entry names an entry, or one to create."""
		for fieldname, value in self.defaults.items():
			field = self.fields.get(fieldname) or {}
			if not field.get("links_to") or fieldname in self.create_missing:
				continue
			target = self.values.get_target(field)
			if missing := [name for name in split_list(value) if not target.find(name)]:
				yield (
					fieldname,
					_("{0}: {1} is not in {2}.").format(field["label"], ", ".join(missing), target.label),
				)

	def get_unmatched(self, preview: dict) -> dict[str, list[str]]:
		"""The names in each mapped reference column that no entry has, by fieldname. A name in the import's
		own collection that is a record of this import is not missing: the run makes it."""
		column_values, unmatched = preview.get("column_values") or {}, {}
		own_records = {name.lower() for name in preview.get("record_names") or ()}
		for column, fieldname in self.field_map.items():
			field = self.fields.get(fieldname) or {}
			if field.get("links_to") and column_values.get(column):
				target, is_own = self.values.get_target(field), field["links_to"] == self.collection.name
				names = dict.fromkeys(name for value in column_values[column] for name in split_list(value))
				missing = [
					name
					for name in names
					if not target.find(name) and not (is_own and name.lower() in own_records)
				]
				if missing:
					unmatched[fieldname] = missing
		return unmatched

	def get_unmatched_problems(self, preview: dict):
		"""A required reference must create the names it lacks, or fall back on one entry."""
		for fieldname, names in self.get_unmatched(preview).items():
			field = self.fields[fieldname]
			if field["reqd"] and fieldname not in self.create_missing and fieldname not in self.defaults:
				more = len(names) - SHOWN_NAMES
				shown = ", ".join(names[:SHOWN_NAMES]) + (_(" and {0} more").format(more) if more > 0 else "")
				message = _("{0}: {1} is not in {2}. Create them, or pick one entry.")
				yield fieldname, message.format(field["label"], shown, self.values.get_target(field).label)

	def get_gaps(self, preview: dict) -> dict[str, int]:
		"""How many records leave a required field's column empty, by fieldname, when no default fills them."""
		gaps, read, filled = {}, preview.get("read") or 0, preview.get("filled") or {}
		for column, fieldname in self.field_map.items():
			field = self.fields.get(fieldname) or {}
			if field.get("reqd") and fieldname not in self.defaults and column in filled:
				if missing := read - filled[column]:
					gaps[fieldname] = missing
		return gaps

	def get_gap_problems(self, preview: dict):
		for fieldname, missing in self.get_gaps(preview).items():
			field = self.fields[fieldname]
			column = next(column for column, name in self.field_map.items() if name == fieldname)
			message = _("{0}: {1} of {2} have no {3}. Pick one value for them.")
			yield (
				fieldname,
				message.format(field["label"], missing, preview["read"], self.columns[column].label),
			)

	def get_check(self, preview: dict) -> dict:
		unmatched = self.get_unmatched(preview)
		reference_fields = [field for field in self.fields.values() if field.get("links_to")]
		return {
			"field_map": self.field_map,
			"problems": [
				{"field": fieldname, "message": message}
				for fieldname, message in self.get_field_problems(preview)
			],
			"unmatched": unmatched,
			"gaps": self.get_gaps(preview),
			"can_create": {
				field["fieldname"]: self.values.get_target(field).can_create for field in reference_fields
			},
		}

	def import_record(self, record: ImportedRecord) -> str:
		"""Imported, updated, or skipped when the collection has the slug and the import keeps entries."""
		filters = {"collection": self.collection.name, "slug": record.entry_slug}
		existing = frappe.db.get_value(ENTRY_DOCTYPE, filters)
		if existing and not self.update_existing:
			return "skipped"
		self.values.deferred = {}
		values = {"title": record.title, **self.get_values(record)}
		if existing:
			entry = frappe.get_doc(ENTRY_DOCTYPE, existing)
			entry.set_values(values)
			entry.save()
		else:
			entry = new_entry(self.collection, {"slug": record.entry_slug, "published": 0, **values})
		if own := self.values.targets.get(self.collection.name):
			own.add(entry.name, record.title, record.entry_slug)
		if self.values.deferred:
			self.pending.append((entry.name, self.values.deferred))
		return "updated" if existing else "imported"

	def get_values(self, record: ImportedRecord) -> dict:
		values = {
			fieldname: self.values.convert(
				record.values.get(column), self.columns[column], self.fields[fieldname], record.source_url
			)
			for column, fieldname in self.field_map.items()
		}
		for fieldname, value in self.defaults.items():
			if is_empty(values.get(fieldname)) and fieldname not in self.values.deferred:
				values[fieldname] = self.get_default(self.fields[fieldname], value)
		return {fieldname: value for fieldname, value in values.items() if not is_empty(value)}

	def get_default(self, field: dict, value):
		"""A reference's default is found as a source's name is, so it can be a title, or a new entry."""
		if not field.get("links_to"):
			return value
		names = self.values.get_entries(field, split_list(value), can_defer=False)
		return names if field["fieldtype"] == "Table MultiSelect" else next(iter(names), None)

	def resolve_pending(self) -> None:
		"""Fills the references to records further on in the import, now that every record exists. A name
		still missing gets the field's rule: created, the default, or left out."""
		for name, deferred in self.pending:
			try:
				self.fill_references(name, deferred)
			except frappe.ValidationError as error:
				self.failures.append(f"{name}: {error}")
		self.pending = []

	def fill_references(self, name: str, deferred: dict[str, list[str]]) -> None:
		entry = frappe.get_doc(ENTRY_DOCTYPE, name)
		for fieldname, names in deferred.items():
			field = self.fields[fieldname]
			found = self.values.get_entries(field, names, can_defer=False)
			if field["fieldtype"] == "Table MultiSelect":
				value = [*(entry.values.get(fieldname) or []), *found]
			elif found:
				value = found[0]
			else:
				value = (
					self.get_default(field, self.defaults[fieldname]) if fieldname in self.defaults else None
				)
			if not is_empty(value):
				entry.set_values({fieldname: value})
		entry.save()
