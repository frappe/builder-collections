"""What every source gives the importer, and the ways sources read the web and uploaded files."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime

import frappe
from bs4 import BeautifulSoup, Tag
from builder.public_fetch import public_session
from dateutil import parser as date_parser
from frappe import _

from builder_collections.imports.records import Column, ImportedRecord

USER_AGENT = "Mozilla/5.0 (compatible; FrappeBuilderCollections/1.0)"
TIMEOUT = 15
MAX_PAGE_BYTES = 2_000_000


class Source:
	"""Gives records one at a time. A record it cannot read goes to `failures`, and the others still come."""

	# how many records a check reads. None reads them all, for a source that reads them in one go
	check_limit: int | None = None

	def __init__(self):
		self.failures: list[str] = []

	@property
	def columns(self) -> list[Column]:
		raise NotImplementedError

	def get_records(self) -> Iterator[ImportedRecord]:
		raise NotImplementedError


@dataclass
class FetchedFile:
	content: bytes
	url: str
	content_type: str


def fetch(url: str, max_bytes: int = MAX_PAGE_BYTES) -> FetchedFile:
	"""GET through Builder's public_session, which refuses private addresses on every redirect."""
	response = public_session().get(url, timeout=TIMEOUT, stream=True, headers={"User-Agent": USER_AGENT})
	try:
		if response.status_code >= 400:
			frappe.throw(_("{0} answered HTTP {1}.").format(url, response.status_code))
		chunks, size = [], 0
		for chunk in response.iter_content(chunk_size=65536):
			size += len(chunk)
			if size > max_bytes:
				frappe.throw(_("{0} is larger than {1} bytes.").format(url, max_bytes))
			chunks.append(chunk)
	finally:
		response.close()
	content_type = (response.headers.get("content-type") or "").split(";")[0].strip().lower()
	return FetchedFile(b"".join(chunks), response.url, content_type)


def read_uploaded_file(file_url: str) -> bytes:
	"""An uploaded export is a private File, so the user must be able to read it."""
	if not file_url:
		frappe.throw(_("Upload a file to import."))
	file = frappe.get_doc("File", {"file_url": file_url})
	file.check_permission("read")
	# Frappe decodes a text file, and gives any other file as bytes
	content = file.get_content()
	return content.encode() if isinstance(content, str) else content


def parse_date(text: str | None) -> datetime | None:
	if not text:
		return None
	try:
		return date_parser.parse(text, fuzzy=True)
	except ValueError, OverflowError:
		return None


def split_list(value) -> list[str]:
	"""A list, or text with one name per `;`, or per `,` when it has no `;`, as an export writes it."""
	if isinstance(value, list):
		return [str(item).strip() for item in value if str(item).strip()]
	text = str(value or "")
	return [part.strip() for part in text.split(";" if ";" in text else ",") if part.strip()]


def is_tracking_pixel(image: Tag) -> bool:
	"""A 1 by 1 image, such as the one Medium adds to each feed item to count its readers."""
	return image.get("width") == "1" and image.get("height") == "1"


def take_cover_image(html: str) -> tuple[str | None, str]:
	"""The first image of a post, for a source that names no cover. An image before any text is the post's
	lead image, so it leaves the HTML, as a page shows the cover above the text."""
	soup = BeautifulSoup(html or "", "html.parser")
	image = get_first_image(soup)
	if not image:
		return None, html
	lead = get_lead_element(image)
	if not lead:
		return image["src"], html
	cover = image["src"]
	lead.decompose()
	return cover, str(soup)


def has_lead_image(html: str) -> bool:
	image = get_first_image(BeautifulSoup(html or "", "html.parser"))
	return bool(image and get_lead_element(image))


def get_first_image(soup: BeautifulSoup) -> Tag | None:
	return next((img for img in soup.find_all("img") if img.get("src") and not is_tracking_pixel(img)), None)


def get_lead_element(image: Tag) -> Tag | None:
	"""The image's figure, or a paragraph that holds only the image, when no text comes before it."""
	parent = image.parent
	lead = image.find_parent("figure") or (
		parent if parent and parent.name == "p" and not parent.get_text(strip=True) else image
	)
	return None if "".join(lead.find_all_previous(string=True)).strip() else lead
