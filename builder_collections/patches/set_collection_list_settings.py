import frappe

LIST_SETTINGS = {"title_field": "title", "show_title_field_in_link": 1}
LISTED = {"in_list_view": 1, "in_standard_filter": 1}
STANDARD_FIELDS = (
	{"fieldname": "title", **LISTED},
	{"fieldname": "slug", "in_list_view": 1},
	{"fieldname": "published", "in_list_view": 1},
)
LIST_FLAGS = ("in_list_view", "in_standard_filter")


def execute():
	"""Collections made before the list settings listed their entries by the hash name."""
	flags = {
		field["fieldname"]: {flag: field.get(flag, 0) for flag in LIST_FLAGS} for field in STANDARD_FIELDS
	}
	for doctype in frappe.get_all("Builder Collection", pluck="name"):
		# a collection made after its entries moved to Builder Collection Entry has no DocType
		if not frappe.db.exists("DocType", doctype):
			continue
		document = frappe.get_doc("DocType", doctype)
		document.update(LIST_SETTINGS)
		for row in document.fields:
			row.update(flags.get(row.fieldname, {"in_standard_filter": int(row.fieldtype == "Link")}))
		document.save(ignore_permissions=True)
