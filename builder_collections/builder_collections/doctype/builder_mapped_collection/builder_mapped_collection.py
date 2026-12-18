# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

"""A collection over an existing DocType. Pages show its chosen fields, and its records are edited in Desk."""

import frappe
from frappe.utils import get_absolute_url

from builder_collections.collections.access import assert_mapping_enabled
from builder_collections.collections.collection import CollectionBase
from builder_collections.collections.registry import MAPPED_COLLECTION_DOCTYPE
from builder_collections.collections.schema import MappedSchema


class BuilderMappedCollection(CollectionBase):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from builder_collections.builder_collections.doctype.builder_mapped_collection_field.builder_mapped_collection_field import (
			BuilderMappedCollectionField,
		)

		label: DF.Data
		mapped_fields: DF.Table[BuilderMappedCollectionField]
		published_field: DF.Data | None
		slug_field: DF.Data
		template_page: DF.Link | None
		url: DF.Data | None
	# end: auto-generated types

	is_mapped = True

	@staticmethod
	def map(
		doctype: str,
		fields: list[str],
		slug_field: str,
		published_field: str | None = None,
		label: str | None = None,
		url: str | None = None,
	) -> "BuilderMappedCollection":
		"""Without a published field, the app adds one to the DocType."""
		collection = frappe.new_doc(
			MAPPED_COLLECTION_DOCTYPE,
			label=label or doctype,
			url=url,
			slug_field=slug_field,
			published_field=published_field,
			mapped_fields=[{"fieldname": fieldname} for fieldname in fields],
		)
		return collection.insert(set_name=doctype)

	@property
	def entry_doctype(self) -> str:
		return self.name

	def get_edit_url(self, entry: str) -> str:
		return get_absolute_url(self.name, entry)

	@property
	def schema(self) -> MappedSchema:
		fieldnames = [row.fieldname for row in self.mapped_fields]
		return MappedSchema(self.name, fieldnames, self.slug_field, self.published_field)

	def before_validate(self):
		# the name is the mapped DocType, and it is set before the first validation
		if self.is_new():
			assert_mapping_enabled()
			self.assert_name_free()
			self.schema.validate()

	def make_schema(self) -> None:
		if self.published_field:
			return
		schema = self.schema
		schema.add_published_field()
		self.db_set("published_field", schema.published_field)
