# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from builder_collections.blog_import.importer import Importer
from builder_collections.blog_import.sources import get_source
from builder_collections.collections import registry


class BuilderCollectionImport(Document):
	"""One run of an import. It runs in the background and commits after each post, so the counts show progress."""

	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		collection: DF.Link
		failed: DF.Int
		field_map: DF.JSON | None
		imported: DF.Int
		log: DF.LongText | None
		skipped: DF.Int
		source: DF.JSON
		status: DF.Literal["Queued", "Running", "Done", "Failed"]
	# end: auto-generated types

	@property
	def source_config(self) -> dict:
		return frappe.parse_json(self.source) or {}

	def validate(self):
		# both refuse a bad config, so a broken import never reaches the queue
		self.get_importer()
		get_source(self.source_config)

	def after_insert(self):
		frappe.enqueue_doc(
			self.doctype, self.name, "run", queue="long", timeout=3600, enqueue_after_commit=True
		)

	def get_importer(self) -> Importer:
		return Importer(registry.get_collection(self.collection), frappe.parse_json(self.field_map) or None)

	def run(self) -> None:
		self.db_set("status", "Running", commit=True)
		importer, source = self.get_importer(), get_source(self.source_config)
		failures = []
		try:
			for post in source.get_posts():
				if error := self.import_post(importer, post):
					failures.append(f"{post.source_url}: {error}")
			status = "Done"
		except Exception:
			frappe.db.rollback()
			failures.append(frappe.get_traceback())
			status = "Failed"
		log = [*source.failures, *importer.failures, *failures]
		failed = self.failed + len(source.failures)
		self.db_set({"status": status, "failed": failed, "log": "\n".join(log)}, commit=True, notify=True)

	def import_post(self, importer: Importer, post) -> str | None:
		"""The error, if the post failed. A failed post rolls back alone, and the import goes on."""
		try:
			if importer.import_post(post):
				self.imported += 1
			else:
				self.skipped += 1
		except Exception as error:
			frappe.db.rollback()
			# the rollback also removed image files that this post saved
			importer.image_urls.clear()
			self.failed += 1
			return str(error) or type(error).__name__
		finally:
			counts = {"imported": self.imported, "skipped": self.skipped, "failed": self.failed}
			self.db_set(counts, commit=True, notify=True)
		return None
