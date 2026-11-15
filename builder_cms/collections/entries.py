"""The entries of one collection, in CMS words, read as the user or for a page."""

import frappe
from frappe import _

from builder_cms.collections.query import EntryQuery
from builder_cms.collections.references import MultiReference
from builder_cms.collections.schema import slugify


class Entries:
	def __init__(self, schema, for_page: bool = False, include_drafts: bool = True):
		"""A page reads past permissions, because visitors are often Guests.

		EntryQuery then limits it to public fields, and without drafts to published entries.
		"""
		self.schema = schema
		self.for_page = for_page
		self.include_drafts = include_drafts
		self.doctype = schema.doctype
		self.entry_query = EntryQuery(schema)

	@property
	def references(self) -> dict[str, MultiReference]:
		return {
			field.fieldname: MultiReference(field)
			for field in self.schema.fields
			if field.fieldtype == "Table MultiSelect"
		}

	def query(
		self,
		fields: list[str] | None = None,
		filters: dict | list | None = None,
		order_by: str = "modified desc",
		start: int = 0,
		page_length: int = 20,
	) -> list[dict]:
		"""Each entry has name, title, slug, published, and modified, plus the fields asked for."""
		references = self.references
		wanted = self.entry_query.read_fields(fields, references)
		rows = frappe.get_list(
			self.doctype,
			fields=self.entry_query.get_select(wanted, references),
			filters=self.entry_query.read_filters(filters, published_only=not self.include_drafts),
			order_by=self.entry_query.read_order_by(order_by),
			start=start,
			page_length=self.entry_query.read_page_length(page_length),
			ignore_permissions=self.for_page,
		)
		return [
			self.describe(row, {name: references[name] for name in wanted if name in references})
			for row in rows
		]

	def describe(self, row: dict, references: dict) -> dict:
		entry = self.entry_query.describe(row)
		entry.update({name: each.to_names(row.get(name)) for name, each in references.items()})
		return entry

	def get(self, name: str) -> dict:
		"""Every public field of one entry. A draft is missing for a visitor."""
		if not frappe.db.exists(self.doctype, name):
			raise frappe.DoesNotExistError(_("{0} {1} not found.").format(self.doctype, name))
		document = frappe.get_doc(self.doctype, name)
		if not self.for_page:
			document.check_permission("read")
		published = self.schema.published_field
		if not self.include_drafts and published and not document.get(published):
			raise frappe.DoesNotExistError(_("{0} {1} not found.").format(self.doctype, name))
		return self.read(document)

	def read(self, document) -> dict:
		row = {field.fieldname: document.get(field.fieldname) for field in self.schema.fields}
		row.update(name=document.name, modified=document.modified)
		row.update(
			{key: document.get(column) for key, column in self.entry_query.vocabulary.items() if column}
		)
		entry = self.entry_query.describe(row)
		entry.update({name: each.read(document) for name, each in self.references.items()})
		return entry

	def save(self, entry: dict) -> dict:
		"""No name inserts. A name changes only the fields the entry holds."""
		self.assert_writable()
		name = entry.get("name")
		document = frappe.get_doc(self.doctype, name) if name else frappe.new_doc(self.doctype)
		writable = [field.fieldname for field in self.schema.fields if not field.read_only]
		document.update({key: entry[key] for key in writable if key in entry and key not in self.references})
		for key, reference in self.references.items():
			if key in entry:
				document.set(key, reference.to_rows(entry[key]))
		document.slug = document.slug or slugify(document.title or "")
		document.save()
		return self.read(document)

	def delete(self, name: str) -> None:
		self.assert_writable()
		frappe.delete_doc(self.doctype, name)

	def assert_writable(self) -> None:
		if not self.schema.is_editable:
			frappe.throw(_("Edit the records of {0} in Desk.").format(self.doctype))
		if self.for_page:
			raise frappe.PermissionError(_("Pages cannot change entries."))
