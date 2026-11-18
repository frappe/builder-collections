import frappe

from builder_collections.collections.schema import LIST_SETTINGS, STANDARD_FIELDS

LIST_FLAGS = ("in_list_view", "in_standard_filter")


def execute():
	"""Collections made before the list settings listed their entries by the hash name."""
	flags = {
		field["fieldname"]: {flag: field.get(flag, 0) for flag in LIST_FLAGS} for field in STANDARD_FIELDS
	}
	for doctype in frappe.get_all("Builder Collection", pluck="name"):
		document = frappe.get_doc("DocType", doctype)
		document.update(LIST_SETTINGS)
		for row in document.fields:
			row.update(flags.get(row.fieldname, {"in_standard_filter": int(row.fieldtype == "Link")}))
		document.save(ignore_permissions=True)
