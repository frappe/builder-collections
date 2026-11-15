"""Who reads entries. The dashboard reads as the user. Pages read for visitors, who are often Guests."""

import frappe


class UserReader:
	"""Frappe's permissions on the collection DocType decide."""

	include_drafts = True
	can_write = True

	def get_list(self, doctype: str, **kwargs) -> list[dict]:
		return frappe.get_list(doctype, **kwargs)

	def get_doc(self, doctype: str, name: str):
		document = frappe.get_doc(doctype, name)
		document.check_permission("read")
		return document


class VisitorReader:
	"""Reads past permissions, so Entries limits it to public fields and, without drafts, to published entries."""

	# TODO: a Builder user who cannot read a collection can still publish a page that lists it.
	# Check on publish that the publisher can read every collection the page lists.

	can_write = False

	def __init__(self, include_drafts: bool = False):
		self.include_drafts = include_drafts

	def get_list(self, doctype: str, **kwargs) -> list[dict]:
		return frappe.get_all(doctype, **kwargs)

	def get_doc(self, doctype: str, name: str):
		return frappe.get_doc(doctype, name)


READERS = {
	"user": UserReader,
	"visitor": lambda: VisitorReader(include_drafts=False),
	"preview": lambda: VisitorReader(include_drafts=True),
}


def get_reader(audience: str):
	if audience not in READERS:
		frappe.throw(frappe._("Unknown audience {0}.").format(audience))
	return READERS[audience]()
