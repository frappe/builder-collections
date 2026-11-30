# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from builder_collections.collections import registry
from builder_collections.collections.registry import IMPORT_DOCTYPE
from builder_collections.imports.importer import Importer
from builder_collections.imports.sources import get_source
from builder_collections.imports.sources.base import Source


class BuilderCollectionImport(Document):
	"""One run of an import. It runs in the background and commits after each record, so the counts show progress."""

	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		collection: DF.Link
		create_missing: DF.JSON | None
		defaults: DF.JSON | None
		failed: DF.Int
		field_map: DF.JSON | None
		imported: DF.Int
		log: DF.LongText | None
		skipped: DF.Int
		source: DF.JSON
		status: DF.Literal["Queued", "Running", "Done", "Failed"]
		total: DF.Int
		update_existing: DF.Check
		updated: DF.Int
	# end: auto-generated types

	def validate(self):
		# a bad config fails here, so a broken import never reaches the queue
		self.get_importer(self.get_source()).assert_ready()

	def after_insert(self):
		frappe.enqueue_doc(
			self.doctype, self.name, "run", queue="long", timeout=3600, enqueue_after_commit=True
		)

	def get_source(self) -> Source:
		return get_source(frappe.parse_json(self.source) or {})

	def get_importer(self, source: Source) -> Importer:
		return Importer(
			registry.get_collection(self.collection),
			source.columns,
			frappe.parse_json(self.field_map),
			frappe.parse_json(self.defaults),
			frappe.parse_json(self.create_missing),
			bool(self.update_existing),
		)

	def run(self) -> None:
		self.db_set("status", "Running", commit=True, notify=True)
		source = self.get_source()
		importer, failures = self.get_importer(source), []
		try:
			for record in source.get_records():
				if error := self.import_record(importer, record):
					failures.append(f"{record.source_url or record.title}: {error}")
				self.save_progress("Running", source, importer, failures)
			importer.resolve_pending()
			status = "Done"
		except Exception:
			frappe.db.rollback()
			importer.failures.append(frappe.get_traceback())
			status = "Failed"
		self.save_progress(status, source, importer, failures)

	def save_progress(self, status: str, source: Source, importer: Importer, failures: list[str]) -> None:
		"""The counts and the log so far. A record the source cannot read never reaches the importer, so it
		is counted from the source's failures."""
		values = {name: self.get(name) for name in ("imported", "updated", "skipped")}
		values["failed"] = len(source.failures) + len(failures)
		values["log"] = "\n".join([*source.failures, *failures, *importer.failures])
		self.db_set({"status": status, **values}, commit=True, notify=True)

	def import_record(self, importer: Importer, record) -> str | None:
		"""The error, if the record failed. A failed record rolls back alone, and the import goes on."""
		try:
			result = importer.import_record(record)
			self.set(result, self.get(result) + 1)
		except Exception as error:
			frappe.db.rollback()
			# the rollback also removed the image files and the entries this record made
			importer.values.image_urls.clear()
			for target in importer.values.targets.values():
				target.names = None
			return str(error) or type(error).__name__
		return None


def new_import(
	collection: str,
	source: dict,
	field_map: dict | None = None,
	defaults: dict | None = None,
	create_missing: list[str] | None = None,
	update_existing: bool = False,
	total: int | None = None,
) -> BuilderCollectionImport:
	"""Starts an import as the current user. It runs in the background. An uploaded file becomes the
	import's attachment, so it goes when the import goes."""
	collection_import = frappe.get_doc(
		{
			"doctype": IMPORT_DOCTYPE,
			"collection": collection,
			"source": frappe.as_json(source),
			"field_map": frappe.as_json(field_map) if field_map is not None else None,
			"defaults": frappe.as_json(defaults) if defaults else None,
			"create_missing": frappe.as_json(create_missing) if create_missing else None,
			"update_existing": int(update_existing),
			"total": total or 0,
		}
	).insert()
	if file_url := source.get("file_url"):
		attached = {"attached_to_doctype": IMPORT_DOCTYPE, "attached_to_name": collection_import.name}
		frappe.db.set_value("File", {"file_url": file_url, "attached_to_name": ["is", "not set"]}, attached)
	return collection_import


def rerun_import(name: str) -> BuilderCollectionImport:
	"""The same import again, with its source, map and choices. Entries it made are skipped by slug, so this
	retries what failed."""
	previous = frappe.get_doc(IMPORT_DOCTYPE, name)
	previous.check_permission("read")
	return new_import(
		previous.collection,
		frappe.parse_json(previous.source),
		frappe.parse_json(previous.field_map),
		frappe.parse_json(previous.defaults),
		frappe.parse_json(previous.create_missing),
		bool(previous.update_existing),
		previous.total,
	)
