"""Who can use the app.

The access roles are the DocPerms with `create` on `Builder Collection`. The app writes them onto
`Builder Collection Entry`, so Frappe enforces them on every entry of every owned collection.
"""

import frappe
from frappe import _
from frappe.permissions import AUTOMATIC_ROLES, setup_custom_perms

from builder_collections.collections.registry import (
	COLLECTION_DOCTYPE,
	ENTRY_DOCTYPE,
	IMPORT_DOCTYPE,
	MAPPED_COLLECTION_DOCTYPE,
)
from builder_collections.collections.schema import FULL_ACCESS

# they always have access, so no picker shows them
FIXED_ROLES = ("System Manager", "Website Manager")


def is_mapping_enabled() -> bool:
	"""A host such as frappe.page sets `builder_collections_disable_mapping` to keep sites to owned collections."""
	return not frappe.conf.get("builder_collections_disable_mapping")


def assert_mapping_enabled() -> None:
	if not is_mapping_enabled():
		frappe.throw(_("Mapping a DocType is turned off on this site."), frappe.PermissionError)


class CollectionsAccess:
	def __init__(self, user: str | None = None):
		self.user = user or frappe.session.user

	@property
	def is_manager(self) -> bool:
		"""Only a manager sets the access roles or maps an existing DocType."""
		return bool(set(FIXED_ROLES) & set(frappe.get_roles(self.user)))

	@property
	def can_map(self) -> bool:
		return self.is_manager and is_mapping_enabled()

	@property
	def can_create(self) -> bool:
		return bool(frappe.has_permission(COLLECTION_DOCTYPE, "create", user=self.user))

	@property
	def can_import(self) -> bool:
		return bool(frappe.has_permission(IMPORT_DOCTYPE, "create", user=self.user))

	@property
	def can_chat(self) -> bool:
		"""Builder's chat asks for write permission on pages."""
		return bool(frappe.has_permission("Builder Page", "write", user=self.user))

	def as_dict(self) -> dict:
		access = {
			"is_manager": self.is_manager,
			"can_map": self.can_map,
			"can_create": self.can_create,
			"can_import": self.can_import,
			"can_chat": self.can_chat,
		}
		if self.is_manager:
			access.update(access_roles=get_access_roles(), assignable_roles=get_assignable_roles())
		return access

	def assert_manager(self) -> None:
		if not self.is_manager:
			frappe.throw(_("Only a System Manager or a Website Manager can do this."), frappe.PermissionError)

	def assert_can_map(self) -> None:
		assert_mapping_enabled()
		self.assert_manager()


def get_assignable_roles() -> list[str]:
	"""Frappe refuses custom and automatic roles on a custom DocType unless Administrator saves it."""
	return frappe.get_all(
		"Role",
		filters={"is_custom": 0, "disabled": 0, "name": ("not in", [*AUTOMATIC_ROLES, *FIXED_ROLES])},
		pluck="name",
		order_by="name asc",
	)


def get_access_roles() -> list[str]:
	"""Reads the rows, not the meta: the meta leaves out Custom DocPerm during an install or a patch."""
	has_custom = frappe.db.exists("Custom DocPerm", {"parent": COLLECTION_DOCTYPE})
	roles = frappe.get_all(
		"Custom DocPerm" if has_custom else "DocPerm",
		filters={"parent": COLLECTION_DOCTYPE, "permlevel": 0, "create": 1},
		pluck="role",
	)
	return sorted({role for role in roles if role not in FIXED_ROLES})


def set_access_roles(roles: list[str]) -> list[str]:
	CollectionsAccess().assert_manager()
	refused = sorted(set(roles) - set(get_assignable_roles()))
	if refused:
		frappe.throw(_("These roles cannot get access to collections: {0}").format(", ".join(refused)))
	setup_custom_perms(COLLECTION_DOCTYPE)
	current = set(get_access_roles())
	for role in current - set(roles):
		remove_role(COLLECTION_DOCTYPE, role)
	for role in set(roles) - current:
		add_role(COLLECTION_DOCTYPE, role, FULL_ACCESS)
	sync_all_collections()
	return get_access_roles()


def add_role(parent: str, role: str, access: dict) -> None:
	row = {"parent": parent, "parenttype": "DocType", "parentfield": "permissions", "role": role}
	frappe.get_doc({"doctype": "Custom DocPerm", "permlevel": 0, **row, **access}).insert(
		ignore_permissions=True
	)


def remove_role(parent: str, role: str) -> None:
	for name in frappe.get_all("Custom DocPerm", filters={"parent": parent, "role": role}, pluck="name"):
		frappe.delete_doc("Custom DocPerm", name, ignore_permissions=True, force=True)


def sync_all_collections(doc=None, method=None) -> None:
	"""Also a `Custom DocPerm` hook, because Desk's Role Permission Manager changes the access roles too."""
	if doc and doc.parent != COLLECTION_DOCTYPE:
		return
	sync_roles(ENTRY_DOCTYPE, FULL_ACCESS)
	# an import only makes entries, so whoever makes entries may import
	sync_roles(IMPORT_DOCTYPE, FULL_ACCESS)
	# only a manager makes a mapped collection, so the access roles only read them
	sync_roles(MAPPED_COLLECTION_DOCTYPE, {"read": 1})


def sync_roles(doctype: str, access: dict) -> None:
	"""Gives each access role `access` on `doctype`, and takes it from roles that lost access."""
	setup_custom_perms(doctype)
	wanted = set(get_access_roles())
	filters = {"parent": doctype, "role": ["not in", FIXED_ROLES]}
	current = set(frappe.get_all("Custom DocPerm", filters=filters, pluck="role"))
	for role in current - wanted:
		remove_role(doctype, role)
	for role in wanted - current:
		add_role(doctype, role, access)
