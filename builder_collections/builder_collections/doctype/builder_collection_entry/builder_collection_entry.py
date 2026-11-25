# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

"""One entry of an owned collection. Its own fields are keys of `data`. Callers see one flat entry:
name, title, slug, published, and each field by its fieldname."""

import frappe
from frappe import _
from frappe.core.doctype.file.utils import _attach_field_values
from frappe.model.document import Document

from builder_collections.collections.entries import find_referencing_entry
from builder_collections.collections.entry_data import assert_references_exist, clean_data
from builder_collections.collections.registry import COLLECTION_DOCTYPE, ENTRY_DOCTYPE, get_collection_doctype

COLUMNS = ("title", "slug", "published")
SHOWN_COLUMNS = ("name", *COLUMNS, "modified", "creation", "owner", "modified_by")


class BuilderCollectionEntry(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		collection: DF.Link
		data: DF.JSON | None
		published: DF.Check
		slug: DF.Data | None
		title: DF.Data | None
	# end: auto-generated types

	@property
	def values(self) -> dict:
		return frappe.parse_json(self.data) or {}

	def set_values(self, values: dict) -> None:
		"""Title, slug and published are columns. Every other key goes into `data`, next to the keys it has."""
		data = self.values
		for key, value in values.items():
			if key in COLUMNS:
				self.set(key, value)
			else:
				data[key] = value
		self.data = data

	def as_entry(self) -> dict:
		return {**{key: self.get(key) for key in SHOWN_COLUMNS}, **self.values}

	def validate(self):
		collection = self.get_collection()
		self.data = clean_data(collection, self.values)
		self.assert_required(collection)
		self.assert_slug_free()
		assert_references_exist(collection, self.values)

	def get_collection(self):
		if get_collection_doctype(self.collection) != COLLECTION_DOCTYPE:
			frappe.throw(_("{0} is not a collection whose entries the app keeps.").format(self.collection))
		return frappe.get_cached_doc(COLLECTION_DOCTYPE, self.collection)

	def assert_required(self, collection) -> None:
		"""As Frappe words a missing required value, with the collection's name in place of a DocType's."""
		required = [("title", "Title"), ("slug", "Slug")]
		required += [(field.fieldname, field.label) for field in collection.entry_fields if field.reqd]
		values = {**self.values, **{key: self.get(key) for key in COLUMNS}}
		for fieldname, label in required:
			if values.get(fieldname) in (None, "", []):
				frappe.throw(
					_("Error: Value missing for {0}: {1}").format(self.collection, _(label)),
					frappe.MandatoryError,
				)

	def assert_slug_free(self) -> None:
		filters = {"collection": self.collection, "slug": self.slug, "name": ["!=", self.name]}
		if frappe.db.exists(ENTRY_DOCTYPE, filters):
			frappe.throw(_("{0} must be unique").format(_("Slug")), frappe.UniqueValidationError)

	def on_update(self):
		"""As Frappe attaches the files of a DocType's image fields. An entry's image fields are keys of `data`."""
		values = self.values
		before = self.get_doc_before_save()
		old_values = before.values if before else {}
		_attach_field_values(
			self,
			[
				(field, values.get(field.fieldname))
				for field in self.get_collection().entry_fields
				if field.fieldtype == "Attach Image"
				and values.get(field.fieldname) != old_values.get(field.fieldname)
			],
		)

	def on_trash(self):
		"""As Frappe refuses to delete a record that a Link holds."""
		if found := find_referencing_entry(self.collection, self.name):
			frappe.throw(
				_("Cannot delete or cancel because {0} {1} is linked with {2} {3}").format(
					self.collection, self.title or self.name, *found
				),
				frappe.LinkExistsError,
			)


def on_doctype_update():
	frappe.db.add_unique(ENTRY_DOCTYPE, ["collection", "slug"])
	frappe.db.add_index(ENTRY_DOCTYPE, ["collection", "published", "modified"])


def get_entry_doc(collection, name: str, ptype: str = "read") -> BuilderCollectionEntry:
	"""An entry of the owned `collection` that the user may `ptype`."""
	doc = frappe.get_doc(ENTRY_DOCTYPE, name)
	if doc.collection != collection.name:
		raise frappe.DoesNotExistError(_("{0} has no entry {1}.").format(collection.label, name))
	doc.check_permission(ptype)
	return doc


def new_entry(collection, values: dict) -> BuilderCollectionEntry:
	doc = frappe.new_doc(ENTRY_DOCTYPE, collection=collection.name)
	doc.set_values(values)
	return doc.insert()
