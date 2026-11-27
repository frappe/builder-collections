# Copyright (c) 2026, stravo1 and contributors
# For license information, please see license.txt

"""Setting the access roles changes DocPerms and commits. So each test deletes what it made."""

import frappe
from frappe.tests import IntegrationTestCase

from builder_collections.builder_collections.doctype.builder_collection.builder_collection import (
	BuilderCollection,
)
from builder_collections.builder_collections.doctype.builder_collection_entry.builder_collection_entry import (
	new_entry,
)
from builder_collections.collections.access import get_access_roles, set_access_roles
from builder_collections.collections.registry import COLLECTION_DOCTYPE, get_collection_doctype

EDITOR_ROLE = "Collection Test Editor"
EDITOR = "collections-editor@example.com"
OUTSIDER = "collections-outsider@example.com"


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


class CollectionsTestCase(IntegrationTestCase):
	"""An editor has an access role. An outsider does not. Tests run as the editor unless they say otherwise."""

	def setUp(self):
		make_user(EDITOR, (make_role(EDITOR_ROLE),))
		make_user(OUTSIDER, ("Blogger",))
		self.addCleanup(self.restore_access_roles, get_access_roles())
		set_access_roles([*get_access_roles(), EDITOR_ROLE])
		frappe.db.commit()
		frappe.set_user(EDITOR)

	def restore_access_roles(self, roles: list[str]) -> None:
		frappe.set_user("Administrator")
		set_access_roles(roles)
		frappe.db.commit()

	def make_collection(self, fields: list[dict] | None = None, url: str | None = None) -> BuilderCollection:
		collection = BuilderCollection.create(f"Test {frappe.generate_hash(length=6)}", fields, url)
		self.addCleanup(self.delete_collection, collection.name)
		return collection

	def delete_collection(self, name: str) -> None:
		frappe.set_user("Administrator")
		if doctype := get_collection_doctype(name):
			frappe.delete_doc(doctype, name)
		frappe.db.commit()


def make_entry(collection: str, **values) -> str:
	"""Inserts as the current user, the way the dashboard saves entries."""
	return new_entry(frappe.get_doc(COLLECTION_DOCTYPE, collection), values).name


class AskingTurn:
	"""Bob's turn, as a tool's handler sees it: confirm stops the handler, as the agent loop's does."""

	def confirm(self, summary: str, args: dict | None = None) -> None:
		from builder.ai.agent.pending import ConfirmationNeeded

		raise ConfirmationNeeded(summary, args)
