"""Finds the entry that a name in a source means, in the collection that a reference field links to."""

import frappe

from builder_collections.builder_collections.doctype.builder_collection_entry.builder_collection_entry import (
	new_entry,
)
from builder_collections.collections import registry
from builder_collections.collections.registry import ENTRY_DOCTYPE
from builder_collections.collections.schema import slugify


class ReferenceTarget:
	"""An owned collection's entries match by title, slug or name, ignoring case. A mapped one's by name."""

	def __init__(self, collection: str):
		self.collection = registry.get_collection(collection)
		self.names: dict[str, str] | None = None

	@property
	def label(self) -> str:
		return self.collection.label

	@property
	def can_create(self) -> bool:
		"""An entry made from a name has only a title, so the collection must need nothing more."""
		if self.collection.is_mapped:
			return False
		return not any(field.reqd for field in self.collection.entry_fields)

	def find(self, value: str) -> str | None:
		if self.collection.is_mapped:
			return frappe.db.exists(self.collection.name, value) or None
		if self.names is None:
			self.names = self.get_names()
		return self.names.get(value.strip().lower())

	def get_names(self) -> dict[str, str]:
		rows = frappe.get_all(
			ENTRY_DOCTYPE, filters={"collection": self.collection.name}, fields=["name", "title", "slug"]
		)
		names = {}
		for row in rows:
			for value in (row.name, row.slug, row.title):
				names.setdefault((value or "").lower(), row.name)
		return names

	def create(self, value: str) -> str:
		"""A draft, as the import's own entries are."""
		name = new_entry(self.collection, {"title": value.strip(), "slug": slugify(value)}).name
		self.add(name, value.strip())
		return name

	def add(self, name: str, *keys: str) -> None:
		"""An entry made after the names were read, such as one the import just made."""
		if self.names is not None:
			for key in (name, *keys):
				self.names.setdefault((key or "").strip().lower(), name)
