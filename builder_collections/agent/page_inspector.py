"""What Bob needs from one page to write a recipe: feeds, groups of post links, the next page link,
the meta tags, and the elements that hold the post. Bob reads this, not the page."""

import re
from collections import Counter, defaultdict
from urllib.parse import urldefrag, urljoin, urlparse

from bs4 import BeautifulSoup, Tag

FEED_TYPES = ("application/rss+xml", "application/atom+xml", "application/feed+json")
META_PREFIXES = ("og:", "article:")
META_NAMES = ("author", "description", "date")
NEXT_WORDS = ("next", "older", "»", "\u203a", "→")
CONTENT_SELECTORS = (
	"article",
	"main",
	"[itemprop='articleBody']",
	".post-content",
	".entry-content",
	".post-body",
	".article-content",
	"#content",
)
MAX_GROUPS = 6
# Tailwind classes such as "md:flex" or "w-1/2" need escapes in a selector, so paths leave them out
PLAIN_CLASS_RE = re.compile(r"^[A-Za-z_-][\w-]*$")
MAX_EXAMPLES = 3


class PageInspector:
	def __init__(self, soup: BeautifulSoup, url: str):
		self.soup = soup
		self.url = url

	def describe(self) -> dict:
		return {
			"url": self.url,
			"title": self.soup.title.get_text(strip=True) if self.soup.title else None,
			"feeds": self.get_feeds(),
			"meta": self.get_meta(),
			"post_link_groups": self.get_link_groups(),
			"next_page_links": self.get_next_page_links(),
			"content_candidates": self.get_content_candidates(),
			"time_tags": [
				{"selector": css_path(tag), "datetime": tag.get("datetime")}
				for tag in self.soup.find_all("time")[:MAX_EXAMPLES]
			],
		}

	def get_feeds(self) -> list[dict]:
		links = self.soup.find_all("link", rel="alternate", href=True)
		return [
			{"type": link.get("type"), "title": link.get("title"), "url": urljoin(self.url, link["href"])}
			for link in links
			if link.get("type") in FEED_TYPES
		]

	def get_meta(self) -> dict:
		meta = {}
		for tag in self.soup.find_all("meta", content=True):
			key = tag.get("property") or tag.get("name") or ""
			if key.startswith(META_PREFIXES) or key in META_NAMES:
				meta[key] = tag["content"][:200]
		return meta

	def get_link_groups(self) -> list[dict]:
		"""Links on this site grouped by path pattern, such as /posts/*, most links first."""
		groups = defaultdict(list)
		host = urlparse(self.url).netloc
		for link in self.soup.find_all("a", href=True):
			url = urldefrag(urljoin(self.url, link["href"])).url
			parsed = urlparse(url)
			*folders, last = parsed.path.rstrip("/").split("/")
			if parsed.netloc == host and folders and last:
				# date folders, as in /blog/2024/05/06/post, put every post in one group
				pattern = "/".join("*" if folder.isdigit() else folder for folder in folders)
				groups[f"{pattern}/*"].append((url, css_path(link)))
		described = [describe_group(pattern, links) for pattern, links in groups.items()]
		described = sorted(
			(group for group in described if group["count"] > 1), key=lambda group: -group["count"]
		)
		return described[:MAX_GROUPS]

	def get_next_page_links(self) -> list[dict]:
		found = []
		for link in self.soup.find_all("a", href=True):
			text = link.get_text(" ", strip=True)
			if "next" in (link.get("rel") or []):
				found.append({"selector": 'a[rel~="next"]', "url": urljoin(self.url, link["href"])})
			elif text and any(word in text.lower() for word in NEXT_WORDS) and len(text) < 30:
				quoted = text.replace('"', '\\"')
				selector = f'{css_path(link)}:-soup-contains("{quoted}")'
				found.append({"selector": selector, "url": urljoin(self.url, link["href"])})
		return found[:MAX_EXAMPLES]

	def get_content_candidates(self) -> list[dict]:
		"""Common post containers, and the elements that hold the most paragraphs."""
		candidates = []
		for selector in CONTENT_SELECTORS:
			if element := self.soup.select_one(selector):
				candidates.append({"selector": selector, "text_length": len(element.get_text(strip=True))})
		parents = Counter(css_path(p.parent) for p in self.soup.find_all("p") if isinstance(p.parent, Tag))
		candidates += [{"selector": path, "paragraphs": count} for path, count in parents.most_common(2)]
		return candidates


def describe_group(pattern: str, links: list[tuple[str, str]]) -> dict:
	urls = list(dict.fromkeys(url for url, _path in links))
	selector = Counter(path for _url, path in links).most_common(1)[0][0]
	return {"pattern": pattern, "count": len(urls), "selector": selector, "examples": urls[:MAX_EXAMPLES]}


def css_path(element: Tag, depth: int = 3) -> str:
	"""A short selector of the element and its parents, such as "article.post h2 a"."""
	parts = []
	while element is not None and element.name not in ("[document]", "html", "body") and len(parts) < depth:
		plain = [name for name in element.get("class") or [] if PLAIN_CLASS_RE.match(name)]
		parts.append(element.name + (f".{plain[0]}" if plain else ""))
		element = element.parent
	return " ".join(reversed(parts))
