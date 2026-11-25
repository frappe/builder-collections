"""Saves posts as draft entries of an owned collection, through the Collections entry API."""

import mimetypes
from urllib.parse import urljoin, urlparse

import frappe
from bs4 import BeautifulSoup
from frappe import _
from frappe.utils.html_utils import sanitize_html

from builder_collections.blog_import.sources.base import ImportedPost, fetch
from builder_collections.builder_collections.doctype.builder_collection_entry.builder_collection_entry import (
	new_entry,
)
from builder_collections.collections.registry import ENTRY_DOCTYPE

UPLOAD_FOLDER = "Home/Builder Uploads"
MAX_IMAGE_BYTES = 10_000_000
# which collection field types can hold each post field, the first one preferred
FIELD_TYPES = {
	"body": ("Text Editor", "Small Text"),
	"cover_image": ("Attach Image", "Data"),
	"published_on": ("Date",),
}


class Importer:
	def __init__(self, collection, field_map: dict[str, str] | None = None):
		if collection.is_mapped:
			frappe.throw(_("{0} is mapped, so its records change in Desk.").format(collection.label))
		self.collection = collection
		self.field_map = field_map or self.get_default_field_map()
		self.validate_field_map()
		self.image_urls: dict[str, str] = {}
		self.failures: list[str] = []

	def get_default_field_map(self) -> dict[str, str]:
		"""Each post field goes to the first collection field of a type that can hold it."""
		field_map = {}
		for post_field, fieldtypes in FIELD_TYPES.items():
			for fieldtype in fieldtypes:
				fields = [f for f in self.collection.fields if f["fieldtype"] == fieldtype]
				if fields and fields[0]["fieldname"] not in field_map.values():
					field_map[post_field] = fields[0]["fieldname"]
					break
		return field_map

	def validate_field_map(self) -> None:
		fieldtypes = {f["fieldname"]: f["fieldtype"] for f in self.collection.fields}
		for post_field, fieldname in self.field_map.items():
			if post_field not in FIELD_TYPES:
				frappe.throw(
					_("A post has no field {0}. It has {1}.").format(post_field, ", ".join(FIELD_TYPES))
				)
			if fieldtypes.get(fieldname) not in FIELD_TYPES[post_field]:
				frappe.throw(
					_("{0} needs a {1} field of {2}.").format(
						post_field, " or ".join(FIELD_TYPES[post_field]), self.collection.label
					)
				)

	def has_post(self, post: ImportedPost) -> bool:
		return bool(frappe.db.exists(ENTRY_DOCTYPE, {"collection": self.collection.name, "slug": post.slug}))

	def import_post(self, post: ImportedPost) -> bool:
		"""False when the collection already has the post's slug."""
		if self.has_post(post):
			return False
		values = {"title": post.title, "slug": post.slug, "published": 0}
		for post_field, fieldname in self.field_map.items():
			values[fieldname] = self.get_value(post, post_field)
		new_entry(self.collection, values)
		return True

	def get_value(self, post: ImportedPost, post_field: str):
		if post_field == "body":
			return self.prepare_body(post)
		if post_field == "cover_image":
			return post.cover_image and self.copy_image(urljoin(post.source_url, post.cover_image))
		return post.published_on

	def prepare_body(self, post: ImportedPost) -> str:
		"""Links become absolute, images become site files, and the HTML is sanitized."""
		soup = BeautifulSoup(post.body, "html.parser")
		for link in soup.find_all("a", href=True):
			link["href"] = urljoin(post.source_url, link["href"])
		for image in soup.find_all("img"):
			# lazy-loading themes keep the real address in data-src
			if src := image.get("data-src") or image.get("src"):
				image["src"] = self.copy_image(urljoin(post.source_url, src))
			for attribute in ("srcset", "data-src", "loading"):
				image.attrs.pop(attribute, None)
		return sanitize_html(str(soup), always_sanitize=True)

	def copy_image(self, url: str) -> str:
		"""The site's copy of the image. On failure the remote URL stays, and the failure is logged."""
		if url not in self.image_urls:
			try:
				self.image_urls[url] = self.save_image(url)
			except frappe.ValidationError as error:
				self.failures.append(_("Image {0}: {1}").format(url, error))
				self.image_urls[url] = url
		return self.image_urls[url]

	def save_image(self, url: str) -> str:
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
