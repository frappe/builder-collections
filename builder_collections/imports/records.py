"""What every source gives an import: records of named values, and the columns that name them."""

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from builder_collections.collections.schema import slugify

# what a column holds. A column maps to a field of a fitting type when no field has its name
KINDS = ("text", "html", "image", "date", "person", "list")
# "/posts/hello/index.html" and "/hello.html" both give "hello"
PAGE_SUFFIX_RE = re.compile(r"(/index)?\.html?$")


@dataclass
class Column:
	name: str
	label: str
	kind: str = "text"

	def as_dict(self) -> dict:
		return {"name": self.name, "label": self.label, "kind": self.kind}


@dataclass
class ImportedRecord:
	"""One future entry. `values` are by column name. A relative address in them is relative to `source_url`."""

	title: str
	values: dict[str, Any] = field(default_factory=dict)
	slug: str | None = None
	source_url: str | None = None

	@property
	def entry_slug(self) -> str:
		"""The source's own slug, else the last part of the record's URL, so the entry keeps the address readers know."""
		if self.slug:
			return slugify(self.slug)
		path = PAGE_SUFFIX_RE.sub("", urlparse(self.source_url or "").path.rstrip("/"))
		return slugify(path.rsplit("/", 1)[-1] or self.title)


# the columns of a blog post. Each blog source gives the ones it can read
BLOG_COLUMNS = {
	column.name: column
	for column in (
		Column("body", "Body", "html"),
		Column("excerpt", "Excerpt"),
		Column("cover_image", "Cover image", "image"),
		Column("published_on", "Published on", "date"),
		Column("author", "Author", "person"),
		Column("categories", "Categories", "list"),
		Column("tags", "Tags", "list"),
	)
}


def get_blog_columns(*names: str) -> list[Column]:
	return [BLOG_COLUMNS[name] for name in names]
