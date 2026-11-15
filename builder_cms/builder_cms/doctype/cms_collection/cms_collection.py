# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

"""A collection the CMS owns: it makes the DocType `CMS <label>` and every field in it."""

import frappe
from frappe import _

from builder_cms.collections.access import get_collection_roles
from builder_cms.collections.collection import CollectionBase
from builder_cms.collections.registry import COLLECTION_DOCTYPE
from builder_cms.collections.schema import PREFIX, OwnedSchema


class CMSCollection(CollectionBase):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		label: DF.Data
		template_page: DF.Link | None
		url: DF.Data | None
	# end: auto-generated types

	@staticmethod
	def create(label: str, fields: list[dict] | None = None, url: str | None = None) -> "CMSCollection":
		collection = frappe.new_doc(COLLECTION_DOCTYPE, label=label, url=url)
		# fields are not DocFields, so they reach the hooks through flags
		collection.flags.fields = fields or []
		return collection.insert()

	@property
	def schema(self) -> OwnedSchema:
		return OwnedSchema(self.name)

	def before_insert(self):
		self.schema.get_new_field_rows(self.flags.fields or [], taken=())

	def autoname(self):
		self.name = f"{PREFIX}{(self.label or '').strip()}"
		if frappe.db.exists("DocType", self.name):
			frappe.throw(_("A DocType called {0} already exists.").format(self.name))
		self.assert_name_free()

	def make_schema(self) -> None:
		self.schema.create(self.flags.fields or [], get_collection_roles())
