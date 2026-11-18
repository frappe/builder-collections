# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

import frappe

from builder_collections.collections.access import CollectionsAccess, get_access_roles, set_access_roles
from builder_collections.tests.fixtures import EDITOR, EDITOR_ROLE, CollectionsTestCase, make_role


class TestAccess(CollectionsTestCase):
	def get_doctype_roles(self, doctype: str) -> list[str]:
		return sorted(frappe.get_all("DocPerm", filters={"parent": doctype}, pluck="role"))

	def test_a_new_access_role_reaches_every_collection(self):
		collection = self.make_collection()
		frappe.set_user("Administrator")

		set_access_roles([*get_access_roles(), make_role("Collection Test Author")])

		self.assertIn("Collection Test Author", self.get_doctype_roles(collection.name))

	def test_a_removed_access_role_leaves_every_collection(self):
		collection = self.make_collection()
		frappe.set_user("Administrator")

		set_access_roles([role for role in get_access_roles() if role != EDITOR_ROLE])

		self.assertNotIn(EDITOR_ROLE, self.get_doctype_roles(collection.name))

	def test_only_a_manager_sets_roles_and_sees_them(self):
		access = CollectionsAccess(EDITOR)

		self.assertEqual(access.as_dict(), {"is_manager": False, "can_create": True})
		with self.assertRaises(frappe.PermissionError):
			set_access_roles([])

	def test_custom_and_automatic_roles_are_refused(self):
		frappe.set_user("Administrator")

		with self.assertRaises(frappe.ValidationError):
			set_access_roles(["Guest"])

	def test_mapped_collection_read_rows_follow_the_access_roles(self):
		frappe.set_user("Administrator")
		filters = {"parent": "Builder Mapped Collection", "role": EDITOR_ROLE}
		frappe.db.delete("Custom DocPerm", filters)

		set_access_roles(get_access_roles())

		self.assertEqual(frappe.get_all("Custom DocPerm", filters=filters, pluck="read"), [1])
