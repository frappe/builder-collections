"""Where records come from. A source config is a dict with a type:

{"type": "feed", "url": "https://jane.dev/index.xml"}
{"type": "scrape", "index_url": ..., "post_links": ..., "next_page": ..., "fields": {...}}
{"type": "csv" | "wordpress" | "medium", "file_url": an uploaded private file}
"""

import frappe
from frappe import _

from builder_collections.imports.sources.base import Source
from builder_collections.imports.sources.csv_file import CsvSource
from builder_collections.imports.sources.feed import FeedSource
from builder_collections.imports.sources.medium import MediumExport
from builder_collections.imports.sources.scrape import ScrapedSite
from builder_collections.imports.sources.wordpress import WordPressExport

SOURCE_TYPES = {
	"feed": FeedSource,
	"scrape": ScrapedSite,
	"csv": CsvSource,
	"wordpress": WordPressExport,
	"medium": MediumExport,
}


def get_source(config: dict) -> Source:
	source_type = SOURCE_TYPES.get((config or {}).get("type"))
	if not source_type:
		frappe.throw(_("A source type is one of {0}.").format(", ".join(SOURCE_TYPES)))
	return source_type.from_config(config)
