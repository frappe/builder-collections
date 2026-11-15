"""Who can use the CMS.

The CMS roles are the DocPerms with `create` on `CMS Collection`. The app writes them onto
each owned collection DocType, so Frappe enforces them on every entry.
"""

import frappe
from frappe import _
from frappe.permissions import AUTOMATIC_ROLES, setup_custom_perms

from builder_cms.collections.registry import COLLECTION_DOCTYPE, MAPPED_COLLECTION_DOCTYPE
from builder_cms.collections.schema import FULL_ACCESS

# they always have access, so no picker shows them
FIXED_ROLES = ("System Manager", "Website Manager")


class CMSAccess:
	def __init__(self, user: str | None = None):
		self.user = user or frappe.session.user

	@property
	def is_manager(self) -> bool:
		"""Only a manager sets the CMS roles or maps an existing DocType."""
		return bool(set(FIXED_ROLES) & set(frappe.get_roles(self.user)))

	@property
	def can_create(self) -> bool:
		return bool(frappe.has_permission(COLLECTION_DOCTYPE, "create", user=self.user))

	def as_dict(self) -> dict:
		access = {"is_manager": self.is_manager, "can_create": self.can_create}
		if self.is_manager:
			access.update(cms_roles=get_cms_roles(), assignable_roles=get_assignable_roles())
		return access

	def assert_manager(self) -> None:
		if not self.is_manager:
			frappe.throw(_("Only a System Manager or a Website Manager can do this."), frappe.PermissionError)


def has_app_permission() -> bool:
	return bool(frappe.has_permission(COLLECTION_DOCTYPE, "read"))


def get_assignable_roles() -> list[str]:
	"""Frappe refuses custom and automatic roles on a custom DocType unless Administrator saves it."""
	return frappe.get_all(
		"Role",
		filters={"is_custom": 0, "disabled": 0, "name": ("not in", [*AUTOMATIC_ROLES, *FIXED_ROLES])},
		pluck="name",
		order_by="name asc",
	)


def get_cms_roles() -> list[str]:
	"""Reads the rows, not the meta: the meta leaves out Custom DocPerm during an install or a patch."""
	has_custom = frappe.db.exists("Custom DocPerm", {"parent": COLLECTION_DOCTYPE})
	roles = frappe.get_all(
		"Custom DocPerm" if has_custom else "DocPerm",
		filters={"parent": COLLECTION_DOCTYPE, "permlevel": 0, "create": 1},
		pluck="role",
	)
	return sorted({role for role in roles if role not in FIXED_ROLES})


def get_collection_roles() -> list[str]:
	return [*FIXED_ROLES, *get_cms_roles()]


def set_cms_roles(roles: list[str]) -> list[str]:
	CMSAccess().assert_manager()
	refused = sorted(set(roles) - set(get_assignable_roles()))
	if refused:
		frappe.throw(_("These roles cannot get CMS access: {0}").format(", ".join(refused)))
	setup_custom_perms(COLLECTION_DOCTYPE)
	current = set(get_cms_roles())
	for role in current - set(roles):
		remove_role(COLLECTION_DOCTYPE, role)
	for role in set(roles) - current:
		add_role(COLLECTION_DOCTYPE, role, FULL_ACCESS)
	sync_all_collections()
	return get_cms_roles()


def add_role(parent: str, role: str, access: dict) -> None:
	row = {"parent": parent, "parenttype": "DocType", "parentfield": "permissions", "role": role}
	frappe.get_doc({"doctype": "Custom DocPerm", "permlevel": 0, **row, **access}).insert(
		ignore_permissions=True
	)


def remove_role(parent: str, role: str) -> None:
	for name in frappe.get_all("Custom DocPerm", filters={"parent": parent, "role": role}, pluck="name"):
		frappe.delete_doc("Custom DocPerm", name, ignore_permissions=True, force=True)


def sync_all_collections(doc=None, method=None) -> None:
	"""Also a `Custom DocPerm` hook, because Desk's Role Permission Manager changes the CMS roles too."""
	if doc and doc.parent != COLLECTION_DOCTYPE:
		return
	roles = get_collection_roles()
	for name in frappe.get_all(COLLECTION_DOCTYPE, pluck="name"):
		frappe.get_doc(COLLECTION_DOCTYPE, name).schema.set_roles(roles)
	sync_mapped_collection_roles()


def sync_mapped_collection_roles() -> None:
	"""The CMS roles read mapped collections. Only a manager makes them, so the roles never get more."""
	setup_custom_perms(MAPPED_COLLECTION_DOCTYPE)
	wanted = set(get_cms_roles())
	filters = {"parent": MAPPED_COLLECTION_DOCTYPE, "role": ["not in", FIXED_ROLES]}
	current = set(frappe.get_all("Custom DocPerm", filters=filters, pluck="role"))
	for role in current - wanted:
		remove_role(MAPPED_COLLECTION_DOCTYPE, role)
	for role in wanted - current:
		add_role(MAPPED_COLLECTION_DOCTYPE, role, {"read": 1})
