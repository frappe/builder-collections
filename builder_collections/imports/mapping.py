"""Which collection field each column fills: the field with its name, else one of a type that fits it."""

from builder_collections.collections.schema import slugify
from builder_collections.imports.records import Column

# the field types that a column of each kind can fill. A text column fills any field
FIELD_TYPES = {
	"html": ("Text Editor", "Small Text", "Data"),
	"image": ("Attach Image", "Data"),
	"date": ("Date", "Data"),
	"person": ("Link", "Data", "Small Text"),
	"list": ("Table MultiSelect", "Small Text", "Data"),
}
# where a column goes when no field has its name. A person or a list could fit any reference, so it goes by name only
AUTO_FIELD_TYPES = {"html": ("Text Editor", "Small Text"), "image": ("Attach Image",), "date": ("Date",)}
# other names that a collection may give the field for a blog column
ALIASES = {
	"body": ("content", "post"),
	"cover_image": ("featured_image", "image", "cover", "thumbnail"),
	"published_on": ("publication_date", "published_at", "date"),
	"excerpt": ("summary", "description", "subtitle"),
	"author": ("authors", "writer"),
	"tags": ("tag",),
	"categories": ("category",),
}
# a record keeps its own title and slug, so no column maps to them
RECORD_FIELDS = ("title", "slug")
NEW_FIELD_TYPES = {
	"html": "Text Editor",
	"image": "Attach Image",
	"date": "Date",
	"person": "Data",
	"list": "Small Text",
	"text": "Small Text",
}


def key(text: str) -> str:
	return slugify(text or "", "_")


def get_target_fields(fields: list[dict]) -> list[dict]:
	return [field for field in fields if field["fieldname"] not in RECORD_FIELDS]


def can_fill(column: Column, field: dict) -> bool:
	return column.kind == "text" or field["fieldtype"] in FIELD_TYPES[column.kind]


def suggest_field_map(columns: list[Column], fields: list[dict]) -> dict[str, str]:
	"""Names first, for every column, so a match by type never takes a field that a column names."""
	targets, field_map = get_target_fields(fields), {}
	for column in columns:
		names = {key(column.name), key(column.label), *ALIASES.get(column.name, ())}
		field = next((f for f in targets if names & {f["fieldname"], key(f["label"])}), None)
		if field and can_fill(column, field) and field["fieldname"] not in field_map.values():
			field_map[column.name] = field["fieldname"]
	for column in columns:
		preferred = AUTO_FIELD_TYPES.get(column.kind)
		if column.name in field_map or not preferred:
			continue
		free = [f for f in targets if f["fieldname"] not in field_map.values()]
		matches = (f for fieldtype in preferred for f in free if f["fieldtype"] == fieldtype)
		if field := next(matches, None):
			field_map[column.name] = field["fieldname"]
	return field_map


def get_new_fields(columns: list[Column]) -> list[dict]:
	"""The fields of a collection made for an import: one per column, of the type its kind needs."""
	skipped = {*RECORD_FIELDS, "published"}
	return [
		{"label": column.label, "fieldtype": NEW_FIELD_TYPES[column.kind]}
		for column in columns
		if key(column.label) not in skipped
	]
