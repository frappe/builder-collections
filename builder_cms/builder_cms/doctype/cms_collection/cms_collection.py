# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

"""One collection: a label, a URL, a template page, and the DocType that holds its entries.

The collection is named by that DocType. An owned collection makes it as `CMS <label>`.
A mapped collection reads an existing DocType, shows only its mapped fields, and never changes its records.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from builder_cms.collections.access import CMSAccess, get_collection_roles
from builder_cms.collections.entries import Entries
from builder_cms.collections.references import MultiReference
from builder_cms.collections.registry import COLLECTION_DOCTYPE, is_collection
from builder_cms.collections.schema import PREFIX, MappedSchema, OwnedSchema, slugify
from builder_cms.collections.template_page import (
	delete_template_page,
	make_template_page,
	move_template_page,
)

DESCRIBED_FIELD_KEYS = ("fieldname", "label", "fieldtype", "reqd", "options")


def normalize_url(url: str) -> str:
	"""`blog`, `/blog/`, and ` /Blog ` all become `/blog`."""
	segments = [slugify(segment) for segment in url.split("/")]
	return "/" + "/".join(segment for segment in segments if segment)


class CMSCollection(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from builder_cms.builder_cms.doctype.cms_mapped_field.cms_mapped_field import CMSMappedField

		label: DF.Data
		mapped_doctype: DF.Link | None
		mapped_fields: DF.Table[CMSMappedField]
		published_field: DF.Data | None
		slug_field: DF.Data | None
		template_page: DF.Link | None
		url: DF.Data | None
	# end: auto-generated types

	@staticmethod
	def create(label: str, fields: list[dict] | None = None, url: str | None = None) -> "CMSCollection":
		collection = frappe.new_doc(COLLECTION_DOCTYPE, label=label, url=url)
		# fields are not DocFields, so they reach the hooks through flags
		collection.flags.fields = fields or []
		return collection.insert()

	@staticmethod
	def map(
		doctype: str,
		fields: list[str],
		slug_field: str,
		published_field: str | None = None,
		label: str | None = None,
		url: str | None = None,
	) -> "CMSCollection":
		"""Without a published field, the CMS adds one to the DocType."""
		collection = frappe.new_doc(
			COLLECTION_DOCTYPE,
			mapped_doctype=doctype,
			label=label or doctype,
			url=url,
			slug_field=slug_field,
			published_field=published_field,
			mapped_fields=[{"fieldname": fieldname} for fieldname in fields],
		)
		return collection.insert()

	@property
	def is_mapped(self) -> bool:
		return bool(self.mapped_doctype)

	@property
	def schema(self) -> OwnedSchema | MappedSchema:
		if not self.is_mapped:
			return OwnedSchema(self.name)
		fieldnames = [row.fieldname for row in self.mapped_fields]
		return MappedSchema(self.mapped_doctype, fieldnames, self.slug_field, self.published_field)

	@property
	def fields(self) -> list[dict]:
		return [self.describe_field(field) for field in self.schema.fields]

	def describe_field(self, field) -> dict:
		described = {key: field.get(key) for key in DESCRIBED_FIELD_KEYS}
		if field.fieldtype == "Table MultiSelect":
			described["links_to"] = MultiReference(field).links_to
		elif field.fieldtype == "Link" and is_collection(field.options):
			described["links_to"] = field.options
		return described

	def entries(self) -> Entries:
		"""Read and write as the user, with Frappe's permissions on the entries DocType."""
		return Entries(self.schema)

	def page_entries(self, include_drafts: bool = False) -> Entries:
		"""Read for a page: past permissions, public fields only, and published entries unless drafts are asked for."""
		# TODO: a Builder user who cannot read a collection can still publish a page that lists it.
		# Check on publish that the publisher can read every collection the page lists.
		return Entries(self.schema, for_page=True, include_drafts=include_drafts)

	def update_fields(self, add=(), change=(), remove=()) -> None:
		self.check_permission("write")
		self.schema.update_fields(list(add), list(change), list(remove))

	def describe(self) -> dict:
		"""The same keys for both kinds. The fields come from `fields`, which costs more."""
		return {
			"name": self.name,
			"label": self.label,
			"is_mapped": self.is_mapped,
			"url": self.url,
			"template_page": self.template_page,
		}

	def before_insert(self):
		if self.is_mapped:
			CMSAccess().assert_manager()
			self.schema.validate()
			return
		self.slug_field, self.published_field = OwnedSchema.slug_field, OwnedSchema.published_field
		self.schema.read_new_fields(self.flags.fields or [], taken=())

	def autoname(self):
		self.name = self.mapped_doctype or f"{PREFIX}{(self.label or '').strip()}"
		if not self.is_mapped and frappe.db.exists("DocType", self.name):
			frappe.throw(_("A DocType called {0} already exists.").format(self.name))

	def validate(self):
		self.url = normalize_url(self.url or self.label)
		if not self.is_new() and self.has_value_changed("url"):
			move_template_page(self.template_page, self.url)

	def after_insert(self):
		# the page goes first: making a DocType commits, and a refused page must leave nothing behind
		self.db_set("template_page", make_template_page(self.label, self.url))
		if not self.is_mapped:
			self.schema.create(self.flags.fields or [], get_collection_roles())
		elif not self.published_field:
			schema = self.schema
			schema.add_published_field()
			self.db_set("published_field", schema.published_field)

	def on_trash(self):
		page = self.template_page
		# Frappe refuses to delete a page that this row still links to
		self.db_set("template_page", None)
		if page and frappe.db.exists("Builder Page", page):
			delete_template_page(page)
		self.schema.delete()
