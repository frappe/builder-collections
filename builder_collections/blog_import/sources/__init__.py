"""Where posts come from. A source config is a dict with a type:

{"type": "feed", "url": "https://jane.dev/index.xml"}
{"type": "scrape", "index_url": ..., "post_links": ..., "next_page": ..., "fields": {...}}
"""

import frappe
from frappe import _

from builder_collections.blog_import.sources.feed import FeedSource
from builder_collections.blog_import.sources.scrape import ScrapedSite

SOURCE_TYPES = {"feed": FeedSource, "scrape": ScrapedSite}


def get_source(config: dict) -> FeedSource | ScrapedSite:
	source_type = SOURCE_TYPES.get((config or {}).get("type"))
	if not source_type:
		frappe.throw(_("A source type is one of {0}.").format(", ".join(SOURCE_TYPES)))
	return source_type.from_config(config)
