"""What every collection has, owned or mapped: a label, a URL, a template page, and entries.

Each kind gives its `schema` and makes it in `make_schema`, after the template page exists.
"""

from urllib.parse import quote

import frappe
from builder.utils import get_builder_path
from frappe import _
from frappe.model.document import Document

from builder_collections.collections.references import get_links_to
from builder_collections.collections.registry import COLLECTION_DOCTYPES
from builder_collections.collections.schema import slugify
from builder_collections.collections.template_page import (
	delete_template_page,
	make_template_page,
	move_template_page,
)

DESCRIBED_FIELD_KEYS = ("fieldname", "label", "fieldtype", "reqd", "options", "in_standard_filter")


def normalize_url(url: str) -> str:
	"""`blog`, `/blog/`, and ` /Blog ` all become `/blog`."""
	segments = [slugify(segment) for segment in url.split("/")]
	return "/" + "/".join(segment for segment in segments if segment)


class CollectionBase(Document):
	is_mapped = False

	@property
	def dashboard_url(self) -> str:
		return f"/{get_builder_path()}/dashboard/collections/{quote(self.name, safe='')}"

	def get_edit_url(self, entry: str) -> str:
		return f"{self.dashboard_url}/entries/{quote(entry, safe='')}"

	def get_entry_links(self, entry: str, slug: str | None) -> dict:
		"""The screens Bob may open for an entry: its form, and the template page showing it, as the
		entry form's Edit Template Page button opens it."""
		links = {"edit_url": self.get_edit_url(entry)}
		if self.template_page and slug:
			page = quote(self.template_page, safe="")
			links["template_page_url"] = f"/{get_builder_path()}/page/{page}?slug={quote(slug, safe='')}"
		return links

	@property
	def schema(self):
		raise NotImplementedError

	def make_schema(self) -> None:
		raise NotImplementedError

	@property
	def fields(self) -> list[dict]:
		return [self.describe_field(field) for field in self.schema.fields]

	@property
	def fieldnames(self) -> list[str]:
		return [field.fieldname for field in self.schema.fields]

	def describe_field(self, field) -> dict:
		described = {key: field.get(key) for key in DESCRIBED_FIELD_KEYS}
		if links_to := get_links_to(field):
			described["links_to"] = links_to
		return described

	def update_fields(self, add=(), change=(), remove=(), order=()) -> None:
		self.check_permission("write")
		self.schema.update_fields(list(add), list(change), list(remove), list(order))
		# the change saves only the DocType, whose room readers cannot join
		self.notify_update()

	def assert_name_free(self) -> None:
		"""A name in both tables would make a lookup find two collections."""
		if any(frappe.db.exists(doctype, self.name) for doctype in COLLECTION_DOCTYPES):
			frappe.throw(_("{0} is a collection already.").format(self.name))

	def validate(self):
		self.url = normalize_url(self.url or self.label)
		if not self.is_new() and self.has_value_changed("url"):
			move_template_page(self.template_page, self.url)

	def after_insert(self):
		# the page goes first: a mapped schema adds a Custom Field, which commits, and a refused page must leave nothing behind
		self.db_set("template_page", make_template_page(self.label, self.url, self.fields))
		self.make_schema()

	def on_trash(self):
		page = self.template_page
		# Frappe refuses to delete a page that this row still links to
		self.db_set("template_page", None)
		if page and frappe.db.exists("Builder Page", page):
			delete_template_page(page)
		self.schema.delete()
