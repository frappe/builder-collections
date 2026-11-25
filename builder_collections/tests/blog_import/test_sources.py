from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from builder_collections.blog_import.sources import get_source
from builder_collections.blog_import.sources.base import ImportedPost
from builder_collections.tests.blog_import.fake_web import serve

RSS = """<rss xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:media="http://search.yahoo.com/mrss/">
<channel><title>Jane</title>
<item><title>Hello World</title><link>https://jane.dev/posts/hello-world/</link>
<description>Short</description><content:encoded><![CDATA[<p>Full <b>post</b></p>]]></content:encoded>
<pubDate>Tue, 02 Jan 2024 10:00:00 GMT</pubDate><media:thumbnail url="https://jane.dev/cover.png"/></item>
<item><title>No Link</title></item>
<item><title>Second</title><link>https://jane.dev/posts/second/</link><description>Only a summary</description></item>
</channel></rss>"""

ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><title>Jane</title>
<entry><title>Atom Post</title><link rel="replies" href="/comments"/><link rel="alternate" href="/notes/atom-post.html"/>
<published>2024-03-04T05:06:07Z</published>
<content type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml"><p>Inline</p></div></content></entry>
</feed>"""

INDEX = """<html><body><article class="post"><h2><a href="/p/one">One</a></h2><a href="/p/one#more">Read more</a></article>
<article class="post"><h2><a href="/p/two">Two</a></h2></article><a class="next" href="/page/2">Older</a></body></html>"""
INDEX_2 = (
	"""<html><body><article class="post"><h2><a href="/p/three">Three</a></h2></article></body></html>"""
)


def post_page(title: str) -> str:
	return f"""<html><head><meta property="og:image" content="/{title}.png"></head><body>
	<h1>{title}</h1><time datetime="2024-05-06">May 6</time><div class="content"><p>About {title}</p></div></body></html>"""


RECIPE = {
	"type": "scrape",
	"index_url": "https://jane.dev/",
	"post_links": "article h2 a",
	"next_page": "a.next",
	"fields": {
		"title": "h1",
		"body": "div.content",
		"published_on": "time@datetime",
		"cover_image": "meta[property='og:image']@content",
	},
}


class TestFeedSource(IntegrationTestCase):
	def test_reads_rss_items_with_the_full_post(self):
		serve(self, {"https://jane.dev/index.xml": (RSS, "application/rss+xml")})
		source = get_source({"type": "feed", "url": "https://jane.dev/index.xml"})
		first, second = source.get_posts()
		self.assertEqual(first.title, "Hello World")
		self.assertEqual(first.slug, "hello-world")
		self.assertEqual(first.body, "<p>Full <b>post</b></p>")
		self.assertEqual(first.cover_image, "https://jane.dev/cover.png")
		self.assertEqual(first.published_on.date().isoformat(), "2024-01-02")
		self.assertEqual(second.body, "Only a summary")
		self.assertEqual(len(source.failures), 1)

	def test_reads_atom_entries(self):
		serve(self, {"https://jane.dev/atom.xml": (ATOM, "application/atom+xml")})
		[post] = get_source({"type": "feed", "url": "https://jane.dev/atom.xml"}).get_posts()
		self.assertEqual(post.source_url, "https://jane.dev/notes/atom-post.html")
		self.assertEqual(post.slug, "atom-post")
		self.assertIn("<p>Inline</p>", post.body)

	def test_refuses_a_page_that_is_not_a_feed(self):
		serve(self, {"https://jane.dev/": (INDEX, "text/html")})
		with self.assertRaises(frappe.ValidationError):
			list(get_source({"type": "feed", "url": "https://jane.dev/"}).get_posts())


class TestScrapedSite(IntegrationTestCase):
	def setUp(self):
		self.session = serve(
			self,
			{
				"https://jane.dev/": (INDEX, "text/html"),
				"https://jane.dev/page/2": (INDEX_2, "text/html"),
				"https://jane.dev/p/one": (post_page("One"), "text/html"),
				"https://jane.dev/p/three": (post_page("Three"), "text/html"),
			},
		)

	def test_follows_the_next_page_and_reads_each_post_once(self):
		source = get_source(RECIPE)
		posts = list(source.get_posts())
		self.assertEqual([post.title for post in posts], ["One", "Three"])
		self.assertEqual(posts[0].body.strip(), "<p>About One</p>")
		self.assertEqual(posts[0].cover_image, "/One.png")
		self.assertEqual(posts[0].published_on.date().isoformat(), "2024-05-06")
		# /p/two answers 404, and the import goes on without it
		self.assertEqual(len(source.failures), 1)
		self.assertIn("https://jane.dev/p/two", source.failures[0])
		self.assertEqual(self.session.requested.count("https://jane.dev/p/one"), 1)

	def test_stops_at_max_pages(self):
		posts = list(get_source({**RECIPE, "max_pages": 1}).get_posts())
		self.assertEqual([post.title for post in posts], ["One"])
		self.assertNotIn("https://jane.dev/page/2", self.session.requested)

	def test_says_when_it_stops_at_the_post_limit(self):
		source = get_source(RECIPE)
		with patch("builder_collections.blog_import.sources.scrape.MAX_POSTS", 1):
			posts = list(source.get_posts())
		self.assertEqual([post.title for post in posts], ["One"])
		self.assertIn("stops at 1 posts, so https://jane.dev/p/two", source.failures[0])

	def test_refuses_a_bad_recipe(self):
		for change in (
			{"fields": {"title": "h1"}},
			{"post_links": "article >> a"},
			{"fields": {**RECIPE["fields"], "author": ".by"}},
			{"max_pages": 500},
		):
			with self.subTest(change=change), self.assertRaises(frappe.ValidationError):
				get_source({**RECIPE, **change})


class TestImportedPost(IntegrationTestCase):
	def test_slug_comes_from_the_post_url(self):
		for url, slug in (
			("https://jane.dev/posts/hello-world/", "hello-world"),
			("https://jane.dev/2024/hello.html", "hello"),
			("https://jane.dev/notes/first/index.html", "first"),
			("https://jane.dev/", "my-title"),
		):
			with self.subTest(url=url):
				self.assertEqual(ImportedPost(title="My Title", source_url=url).slug, slug)
