"""Bob's tools to import a blog. Inspecting and trying run at once. Starting an import asks the user first,
because it makes many entries and fetches many pages of another site."""

from urllib.parse import urlparse

import frappe
from bs4 import BeautifulSoup
from builder.ai.agent import pending

from builder_collections.agent import as_json
from builder_collections.builder_collections.doctype.builder_collection_import.builder_collection_import import (
	new_import,
)
from builder_collections.collections import registry
from builder_collections.collections.registry import ENTRY_DOCTYPE, IMPORT_DOCTYPE
from builder_collections.imports.importer import Importer
from builder_collections.imports.page_inspector import PageInspector
from builder_collections.imports.preview import HTML_TYPES, preview_source
from builder_collections.imports.records import Column
from builder_collections.imports.sources.base import fetch


def inspect_page(ctx, args: dict) -> str:
	file = fetch(args.get("url") or "")
	if file.content_type not in HTML_TYPES:
		return (
			f"{file.url} is {file.content_type or 'of an unknown type'}, not an HTML page. "
			"If it is a feed, try it with blog_import_try_source and type feed."
		)
	return as_json(PageInspector(BeautifulSoup(file.content, "lxml"), file.url).describe())


def try_source(ctx, args: dict) -> str:
	"""So Bob can check the selectors before the user approves."""
	return as_json(preview_source(args.get("source")))


def start_import(ctx, args: dict) -> str:
	"""Runs the import's check first, so Bob asks the user for what the posts lack before proposing."""
	if not (
		frappe.has_permission(IMPORT_DOCTYPE, "create") and frappe.has_permission(ENTRY_DOCTYPE, "create")
	):
		return pending.not_permitted(f"import posts into {args.get('collection')}")
	collection = registry.get_collection(args.get("collection"))
	if collection.is_mapped:
		return f"DECLINED: {collection.label} is mapped, so its records change in Desk. Import into an owned collection."
	config = args.get("source") or {}
	preview = preview_source(config)
	options = {key: args.get(key) or None for key in ("field_map", "defaults", "create_missing")}
	importer = Importer(collection, [Column(**column) for column in preview["columns"]], **options)
	if problems := importer.get_problems(preview):
		return (
			f"DECLINED: {' '.join(problems)} Ask the user, then call blog_import_start again with "
			"defaults (one entry or value for every post) or create_missing (reference fields to fill "
			"with new entries)."
		)
	create_missing = sorted(importer.create_missing)
	ctx.confirm(
		describe_import(config, collection, importer),
		args={
			"source": config,
			"collection": collection.name,
			"field_map": importer.field_map,
			"defaults": importer.defaults,
			"create_missing": create_missing,
		},
	)
	collection_import = new_import(
		collection.name, config, importer.field_map, importer.defaults, create_missing, total=preview["count"]
	)
	return (
		f"Started the import into {collection.label}. It runs in the background, and the posts arrive as drafts. "
		f"Progress shows in {IMPORT_DOCTYPE} {collection_import.name}."
	)


def describe_import(config: dict, collection, importer: Importer) -> str:
	host = urlparse(config.get("url") or config.get("index_url") or "").netloc or config.get("type")
	fields = "".join(f", {column} to {fieldname}" for column, fieldname in importer.field_map.items())
	creates = "".join(
		f" New names in {fieldname} become entries." for fieldname in sorted(importer.create_missing)
	)
	return f"Import the posts from {host} into {collection.label} as drafts? Fields: title, slug{fields}.{creates}"
