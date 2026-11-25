"""Turns a record's values into the values of an entry's fields, by the field's type."""

import mimetypes
from datetime import date, datetime
from urllib.parse import urljoin, urlparse

import frappe
from bs4 import BeautifulSoup
from frappe import _
from frappe.utils.html_utils import sanitize_html

from builder_collections.imports.records import Column
from builder_collections.imports.references import ReferenceTarget
from builder_collections.imports.sources.base import fetch, is_tracking_pixel, parse_date, split_list

UPLOAD_FOLDER = "Home/Builder Uploads"
MAX_IMAGE_BYTES = 10_000_000


def is_empty(value) -> bool:
	return value is None or value == "" or value == []


class ValueConverter:
	"""Copies images to the site once each, and finds or creates the entries that references name."""

	def __init__(self, create_missing: set[str], own_collection: str | None = None):
		self.create_missing = create_missing
		self.own_collection = own_collection
		# names in the import's own collection not found yet, by fieldname, for the record being converted
		self.deferred: dict[str, list[str]] = {}
		self.targets: dict[str, ReferenceTarget] = {}
		self.image_urls: dict[str, str] = {}
		self.failures: list[str] = []

	def convert(self, value, column: Column, field: dict, base_url: str | None):
		if is_empty(value):
			return None
		fieldtype = field["fieldtype"]
		if fieldtype == "Text Editor":
			return self.prepare_html(", ".join(value) if isinstance(value, list) else str(value), base_url)
		if fieldtype == "Attach Image":
			url = urljoin(base_url or "", str(value))
			copied = self.copy_image(url)
			# a cover the import could not copy would show as a broken image, so the field stays empty
			return None if copied == url and urlparse(url).netloc else copied
		if fieldtype == "Date":
			return to_date(value)
		if field.get("links_to"):
			return self.get_reference(value, column, field)
		return to_text(value, column.kind)

	def get_reference(self, value, column: Column, field: dict) -> str | list[str] | None:
		is_list = field["fieldtype"] == "Table MultiSelect"
		names = self.get_entries(
			field, split_list(value) if is_list or column.kind == "list" else [str(value)]
		)
		return names if is_list else next(iter(names), None)

	def get_target(self, field: dict) -> ReferenceTarget:
		if field["links_to"] not in self.targets:
			self.targets[field["links_to"]] = ReferenceTarget(field["links_to"])
		return self.targets[field["links_to"]]

	def get_entries(self, field: dict, values: list[str], can_defer: bool = True) -> list[str]:
		"""A name with no entry is created, if the user chose that for the field, or left out. A name in the
		import's own collection may be a record further on, so it waits for the end of the run."""
		target, names = self.get_target(field), []
		for value in filter(None, (value.strip() for value in values)):
			name = target.find(value)
			if not name and can_defer and self.can_defer(field):
				self.deferred.setdefault(field["fieldname"], []).append(value)
				continue
			if not name and field["fieldname"] in self.create_missing:
				name = target.create(value)
			if name:
				names.append(name)
		return names

	def can_defer(self, field: dict) -> bool:
		"""A required field cannot wait, as its entry must save with a value."""
		return field["links_to"] == self.own_collection and not field.get("reqd")

	def prepare_html(self, html: str, base_url: str | None) -> str:
		"""Links become absolute, images become site files, tracking pixels go, and the HTML is sanitized."""
		soup = BeautifulSoup(html, "html.parser")
		for link in soup.find_all("a", href=True):
			link["href"] = urljoin(base_url or "", link["href"])
		for image in soup.find_all("img"):
			if is_tracking_pixel(image):
				image.decompose()
				continue
			# lazy-loading themes keep the real address in data-src
			if src := image.get("data-src") or image.get("src"):
				image["src"] = self.copy_image(urljoin(base_url or "", src))
			for attribute in ("srcset", "data-src", "loading"):
				image.attrs.pop(attribute, None)
		return sanitize_html(str(soup), always_sanitize=True)

	def copy_image(self, url: str) -> str:
		"""The site's copy of the image. On failure the remote URL stays, and the failure is logged.
		An address on this site, such as one an export wrote, stays as it is."""
		if not urlparse(url).netloc:
			return url
		if url not in self.image_urls:
			try:
				self.image_urls[url] = save_image(url)
			except frappe.ValidationError as error:
				self.failures.append(_("Image {0}: {1}").format(url, error))
				self.image_urls[url] = url
		return self.image_urls[url]


def save_image(url: str) -> str:
	image = fetch(url, MAX_IMAGE_BYTES)
	if not image.content_type.startswith("image/"):
		frappe.throw(_("It is {0}, not an image.").format(image.content_type or _("an unknown type")))
	file_name = urlparse(image.url).path.rsplit("/", 1)[-1] or "image"
	if not mimetypes.guess_type(file_name)[0]:
		file_name += mimetypes.guess_extension(image.content_type) or ""
	file = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": file_name,
			"content": image.content,
			"folder": UPLOAD_FOLDER,
			"is_private": 0,
		}
	).insert()
	return file.file_url


def to_date(value) -> date | None:
	if isinstance(value, datetime):
		return value.date()
	if isinstance(value, date):
		return value
	parsed = parse_date(str(value))
	return parsed and parsed.date()


def to_text(value, kind: str) -> str:
	if isinstance(value, list):
		return ", ".join(map(str, value))
	if kind == "html":
		return BeautifulSoup(str(value), "html.parser").get_text(" ", strip=True)
	if isinstance(value, datetime):
		return value.date().isoformat()
	return str(value).strip()
