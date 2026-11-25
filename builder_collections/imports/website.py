"""A website with no feed. The import works out a scrape recipe from its pages, as Bob does: the largest
group of links on the given page are the posts, and on the first post, the element with the most
paragraphs is the text. The check shows the first posts, so a wrong guess is seen before the import."""

from urllib.parse import urlparse

import frappe
from bs4 import BeautifulSoup
from frappe import _

from builder_collections.imports.page_inspector import PageInspector, css_path
from builder_collections.imports.sources.base import fetch, has_lead_image
from builder_collections.imports.sources.feed import FeedSource

# share images that a site draws for each post, such as Next.js's, which are not a post's own picture
GENERATED_CARDS = ("/opengraph-image", "/twitter-image", "/api/og")
# meta tags that hold a post's parts, by recipe field, the first one found used
META_FIELDS = {
	"excerpt": ("og:description", "description"),
	"cover_image": ("og:image",),
	"published_on": ("article:published_time",),
	"author": ("author", "article:author"),
}


def infer_recipe(url: str) -> dict:
	index = read_page(url)
	groups = index.get_link_groups()
	if not groups:
		frappe.throw(_("{0} has no feed and no post links. Enter the feed address, or ask Bob.").format(url))
	group = groups[0]
	recipe = {
		"type": "scrape",
		"index_url": index.url,
		"post_links": group["selector"],
		"fields": get_fields(read_page(group["examples"][0])),
	}
	if next_links := index.get_next_page_links():
		recipe["next_page"] = next_links[0]["selector"]
	return recipe


def get_feed_source(feed_url: str) -> dict:
	"""A feed's source. A feed of summaries only also names where a post page holds the post, worked out
	from the first post on the feed's own site, as a post elsewhere has another layout."""
	feed = FeedSource(feed_url)
	records = list(feed.get_records())
	if feed.has_full_posts or not records:
		return {"type": "feed", "url": feed_url}
	host = urlparse(feed_url).netloc.removeprefix("www.")
	own = [record for record in records if urlparse(record.source_url).netloc.removeprefix("www.") == host]
	post = read_page((own or records)[0].source_url)
	return {"type": "feed", "url": feed_url, "body": get_body_selector(post)}


def read_page(url: str) -> PageInspector:
	page = fetch(url)
	return PageInspector(BeautifulSoup(page.content, "lxml"), page.url)


def get_fields(post: PageInspector) -> dict[str, str]:
	"""The selectors of one post's parts. A part with no element of its own comes from a meta tag."""
	meta = post.get_meta()
	fields = {
		"title": "h1" if post.soup.h1 else "meta[property='og:title']@content",
		"body": get_body_selector(post),
	}
	if time := post.soup.find("time", datetime=True):
		fields["published_on"] = f"{css_path(time)}@datetime"
	if has_own_cover(post, fields["body"]):
		# the scrape source then takes the post's lead image
		fields["cover_image"] = None
	for field, keys in META_FIELDS.items():
		key = next((key for key in keys if key in meta), None)
		if key and field not in fields and not is_generated_card(meta[key]):
			# Open Graph tags are properties, and plain HTML tags such as author are names
			attribute = "property" if ":" in key else "name"
			fields[field] = f"meta[{attribute}='{key}']@content"
	if "author" not in fields and post.soup.select_one("a[rel~='author']"):
		fields["author"] = "a[rel~='author']"
	return {field: selector for field, selector in fields.items() if selector}


def has_own_cover(post: PageInspector, body_selector: str) -> bool:
	"""A post that opens with an image has a cover of its own, which a share image may not be."""
	body = post.soup.select_one(body_selector)
	return bool(body and has_lead_image(body.decode_contents()))


def is_generated_card(url: str) -> bool:
	return any(path in url for path in GENERATED_CARDS)


def get_body_selector(post: PageInspector) -> str:
	"""The element with the most paragraphs, else the common container with the most text."""
	candidates = post.get_content_candidates()
	if by_paragraphs := [candidate for candidate in candidates if "paragraphs" in candidate]:
		return max(by_paragraphs, key=lambda candidate: candidate["paragraphs"])["selector"]
	if candidates:
		return max(candidates, key=lambda candidate: candidate["text_length"])["selector"]
	frappe.throw(_("No post text found on {0}. Ask Bob to import it.").format(post.url))
