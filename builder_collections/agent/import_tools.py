"""Bob's tools to import a blog. Inspecting and trying run at once. Starting an import asks the user first,
because it makes many entries and fetches many pages of another site."""

from itertools import islice
from urllib.parse import urlparse

import frappe
from bs4 import BeautifulSoup
from builder.ai.agent import pending

from builder_collections.agent import as_json
from builder_collections.agent.page_inspector import PageInspector
from builder_collections.blog_import.importer import Importer
from builder_collections.blog_import.sources import get_source
from builder_collections.blog_import.sources.base import ImportedPost, fetch
from builder_collections.blog_import.sources.scrape import ScrapedSite
from builder_collections.collections import registry
from builder_collections.collections.registry import ENTRY_DOCTYPE, IMPORT_DOCTYPE

HTML_TYPES = ("text/html", "application/xhtml+xml")
SAMPLE_POSTS = 3
PREVIEW_CHARACTERS = 300


def inspect_page(ctx, args: dict) -> str:
	file = fetch(args.get("url") or "")
	if file.content_type not in HTML_TYPES:
		return (
			f"{file.url} is {file.content_type or 'of an unknown type'}, not an HTML page. "
			"If it is a feed, try it with blog_import_try_source and type feed."
		)
	return as_json(PageInspector(BeautifulSoup(file.content, "lxml"), file.url).describe())


def try_source(ctx, args: dict) -> str:
	"""The first posts as the import would read them, so Bob can check the selectors before the user approves."""
	source = get_source(args.get("source"))
	result = {}
	if isinstance(source, ScrapedSite):
		post_urls, next_url = source.get_index_page(source.recipe.index_url)
		result["first_index_page"] = {"post_links": len(post_urls), "next_page": next_url}
	result["sample_posts"] = [describe_post(post) for post in islice(source.get_posts(), SAMPLE_POSTS)]
	result["failures"] = source.failures
	return as_json(result)


def describe_post(post: ImportedPost) -> dict:
	text = BeautifulSoup(post.body, "html.parser").get_text(" ", strip=True)
	return {
		"title": post.title,
		"slug": post.slug,
		"source_url": post.source_url,
		"published_on": post.published_on,
		"cover_image": post.cover_image,
		"body_images": post.body.count("<img"),
		"body_length": len(text),
		"body_start": text[:PREVIEW_CHARACTERS],
	}


def request_start_import(ctx, args: dict) -> str | None:
	collection = registry.get_collection(args.get("collection"))
	if collection.is_mapped:
		return f"DECLINED: {collection.label} is mapped, so its records change in Desk. Import into an owned collection."
	config = args.get("source") or {}
	get_source(config)
	importer = Importer(collection, args.get("field_map") or None)
	if not (
		frappe.has_permission(IMPORT_DOCTYPE, "create") and frappe.has_permission(ENTRY_DOCTYPE, "create")
	):
		return pending.not_permitted(f"import posts into {collection.label}")
	host = urlparse(config.get("url") or config.get("index_url")).netloc
	fields = "".join(f", {post_field} to {fieldname}" for post_field, fieldname in importer.field_map.items())
	summary = f"Import the posts from {host} into {collection.label} as drafts? Fields: title, slug{fields}."
	payload = {"source": config, "collection": collection.name, "field_map": importer.field_map}
	pending.request_confirmation(ctx, "blog_import_start", summary, payload)
	return None
