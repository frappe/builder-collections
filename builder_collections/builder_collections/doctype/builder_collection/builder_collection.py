# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

"""A collection the app owns. Its fields are its `entry_fields` rows, and its entries are rows of
`Builder Collection Entry`. Making one runs no DDL."""

import frappe
from frappe import _
from frappe.model.utils.user_settings import clear_user_settings_cache

from builder_collections.collections.collection import CollectionBase
from builder_collections.collections.entries import clear_referencing_fields
from builder_collections.collections.registry import COLLECTION_DOCTYPE, ENTRY_DOCTYPE, IMPORT_DOCTYPE
from builder_collections.collections.schema import PREFIX, OwnedSchema


class BuilderCollection(CollectionBase):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from builder_collections.builder_collections.doctype.builder_collection_field.builder_collection_field import (
			BuilderCollectionField,
		)

		entry_fields: DF.Table[BuilderCollectionField]
		label: DF.Data
		template_page: DF.Link | None
		url: DF.Data | None
	# end: auto-generated types

	entry_doctype = ENTRY_DOCTYPE

	@staticmethod
	def create(label: str, fields: list[dict] | None = None, url: str | None = None) -> "BuilderCollection":
		collection = frappe.new_doc(COLLECTION_DOCTYPE, label=label, url=url)
		# the API takes fields as the collection editor sends them, and the schema turns them into rows
		collection.flags.fields = fields or []
		return collection.insert()

	@property
	def schema(self) -> OwnedSchema:
		return OwnedSchema(self)

	def before_insert(self):
		self.set("entry_fields", self.schema.get_new_field_rows(self.flags.fields or [], taken=()))

	def autoname(self):
		self.name = f"{PREFIX}{(self.label or '').strip()}"
		self.assert_name_free()

	def on_update(self):
		clear_referencing_fields()

	def on_trash(self):
		"""Its imports go too. A running import would write into a deleted collection, so it waits."""
		imports = frappe.get_all(IMPORT_DOCTYPE, filters={"collection": self.name}, fields=["name", "status"])
		if any(row.status in ("Queued", "Running") for row in imports):
			frappe.throw(_("An import into {0} is running. Delete the collection after it ends.").format(self.label))
		for row in imports:
			frappe.delete_doc(IMPORT_DOCTYPE, row.name, ignore_permissions=True)
		# every user's columns and sort, which a new collection with the same name would get
		clear_user_settings_cache(self.name)
		settings = frappe.qb.Table("__UserSettings")
		frappe.qb.from_(settings).delete().where(settings.doctype == self.name).run()
		super().on_trash()

	def make_schema(self) -> None:
		"""The fields are rows of this collection already, and its entries need no table of their own."""
