# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

"""Making a collection runs DDL, and DDL commits. So each test deletes what it made."""

import frappe
from frappe.tests import IntegrationTestCase

from builder_cms.builder_cms.doctype.cms_collection.cms_collection import CMSCollection
from builder_cms.collections.access import get_cms_roles, set_cms_roles
from builder_cms.collections.registry import get_collection_doctype

EDITOR_ROLE = "CMS Test Editor"
EDITOR = "cms-editor@example.com"
OUTSIDER = "cms-outsider@example.com"


def make_role(name: str) -> str:
	if not frappe.db.exists("Role", name):
		frappe.get_doc({"doctype": "Role", "role_name": name}).insert(ignore_permissions=True)
	return name


def make_user(email: str, roles: tuple[str, ...] = ()) -> str:
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"send_welcome_email": 0,
				"roles": [{"role": role} for role in roles],
			}
		).insert(ignore_permissions=True)
	return email


class CMSTestCase(IntegrationTestCase):
	"""An editor has a CMS role. An outsider does not. Tests run as the editor unless they say otherwise."""

	def setUp(self):
		make_user(EDITOR, (make_role(EDITOR_ROLE),))
		make_user(OUTSIDER, ("Blogger",))
		self.addCleanup(self.restore_cms_roles, get_cms_roles())
		set_cms_roles([*get_cms_roles(), EDITOR_ROLE])
		frappe.db.commit()
		frappe.set_user(EDITOR)

	def restore_cms_roles(self, roles: list[str]) -> None:
		frappe.set_user("Administrator")
		set_cms_roles(roles)
		frappe.db.commit()

	def make_collection(self, fields: list[dict] | None = None, url: str | None = None) -> CMSCollection:
		collection = CMSCollection.create(f"Test {frappe.generate_hash(length=6)}", fields, url)
		self.addCleanup(self.delete_collection, collection.name)
		return collection

	def delete_collection(self, name: str) -> None:
		frappe.set_user("Administrator")
		if doctype := get_collection_doctype(name):
			frappe.delete_doc(doctype, name)
		frappe.db.commit()


def make_entry(collection: str, **values) -> str:
	"""Inserts through Frappe as the current user, the way the dashboard saves entries."""
	return frappe.get_doc({"doctype": collection, **values}).insert().name
