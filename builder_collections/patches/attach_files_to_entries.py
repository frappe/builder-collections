"""Files attached to a record of an old collection DocType now belong to the entry that has the
record's name. The DocType had the collection's name, and each field kept its fieldname as its key in
`data`, so only `attached_to_doctype` changes. Safe to run again."""

import frappe

from builder_collections.collections.registry import COLLECTION_DOCTYPE, ENTRY_DOCTYPE


def execute():
	file = frappe.qb.DocType("File")
	entry = frappe.qb.DocType(ENTRY_DOCTYPE)
	for collection in frappe.get_all(COLLECTION_DOCTYPE, pluck="name"):
		entries = frappe.qb.from_(entry).select(entry.name).where(entry.collection == collection)
		(
			frappe.qb.update(file)
			.set(file.attached_to_doctype, ENTRY_DOCTYPE)
			.where((file.attached_to_doctype == collection) & file.attached_to_name.isin(entries))
			.run()
		)
