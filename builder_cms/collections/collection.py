"""What every collection has, owned or mapped: a label, a URL, a template page, and entries.

A collection is named by the DocType that holds its entries. Each kind gives its `schema`
and makes it in `make_schema`, after the template page exists.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from builder_cms.collections.entries import Entries
from builder_cms.collections.lookup import COLLECTION_DOCTYPES, forget_entry_doctypes, is_collection
from builder_cms.collections.readers import UserReader, VisitorReader
from builder_cms.collections.references import MultiReference
from builder_cms.collections.schema import slugify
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


class CollectionBase(Document):
	is_mapped = False

	@property
	def schema(self):
		raise NotImplementedError

	def make_schema(self) -> None:
		raise NotImplementedError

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

	def entries(self, audience: str = "user") -> Entries:
		"""`user` reads with the user's permissions. `visitor` reads published entries for pages, `preview` drafts too."""
		readers = {
			"user": UserReader(),
			"visitor": VisitorReader(include_drafts=False),
			"preview": VisitorReader(include_drafts=True),
		}
		if audience not in readers:
			frappe.throw(_("Unknown audience {0}.").format(audience))
		return Entries(self.schema, readers[audience])

	def update_fields(self, add=(), change=(), remove=()) -> None:
		self.check_permission("write")
		self.schema.update_fields(list(add), list(change), list(remove))

	def describe(self) -> dict:
		schema = self.schema
		return {
			"name": self.name,
			"label": self.label,
			"is_mapped": self.is_mapped,
			"url": self.url,
			"template_page": self.template_page,
			"slug_field": schema.slug_field,
			"published_field": schema.published_field,
			"fields": self.fields,
		}

	def assert_name_free(self) -> None:
		"""A name in both tables would make a lookup find two collections."""
		others = [doctype for doctype in COLLECTION_DOCTYPES if doctype != self.doctype]
		if any(frappe.db.exists(doctype, self.name) for doctype in others):
			frappe.throw(_("{0} is a collection already.").format(self.name))

	def validate(self):
		self.url = normalize_url(self.url or self.label)
		if not self.is_new() and self.has_value_changed("url"):
			move_template_page(self.template_page, self.url)

	def after_insert(self):
		# the page goes first: making a DocType commits, and a refused page must leave nothing behind
		self.db_set("template_page", make_template_page(self.label, self.url))
		self.make_schema()

	def on_update(self):
		forget_entry_doctypes()

	def on_trash(self):
		page = self.template_page
		# Frappe refuses to delete a page that this row still links to
		self.db_set("template_page", None)
		if page and frappe.db.exists("Builder Page", page):
			delete_template_page(page)
		self.schema.delete()
		forget_entry_doctypes()
