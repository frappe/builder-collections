import frappe
from frappe.tests import IntegrationTestCase

from builder_collections.imports.records import ImportedRecord
from builder_collections.imports.sources import get_source
from builder_collections.tests.imports.fake_web import serve

RSS = """<rss xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:media="http://search.yahoo.com/mrss/" xmlns:dc="http://purl.org/dc/elements/1.1/">
<channel><title>Jane</title>
<item><title>Hello World</title><link>https://blog.example.com/posts/hello-world/</link>
<description>Short</description><content:encoded><![CDATA[<p>Full <b>post</b></p>]]></content:encoded>
<pubDate>Tue, 02 Jan 2024 10:00:00 GMT</pubDate><media:thumbnail url="https://blog.example.com/cover.png"/>
<dc:creator>Jane Doe</dc:creator><category>Travel</category><category>Notes</category></item>
<item><title>No Link</title></item>
<item><title>Second</title><link>https://blog.example.com/posts/second/</link><description>Only a summary</description></item>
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
	"index_url": "https://blog.example.com/",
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
		serve(self, {"https://blog.example.com/index.xml": (RSS, "application/rss+xml")})
		source = get_source({"type": "feed", "url": "https://blog.example.com/index.xml"})
		first, second = source.get_records()
		self.assertEqual(first.title, "Hello World")
		self.assertEqual(first.entry_slug, "hello-world")
		self.assertEqual(first.values["body"], "<p>Full <b>post</b></p>")
		self.assertEqual(first.values["excerpt"], "Short")
		self.assertEqual(first.values["cover_image"], "https://blog.example.com/cover.png")
		self.assertEqual(first.values["published_on"].date().isoformat(), "2024-01-02")
		self.assertEqual((first.values["author"], first.values["tags"]), ("Jane Doe", ["Travel", "Notes"]))
		# with no full post, the summary is the body and there is no excerpt
		self.assertEqual((second.values["body"], second.values["excerpt"]), ("Only a summary", ""))
		self.assertEqual(len(source.failures), 1)

	def test_reads_atom_entries(self):
		serve(self, {"https://blog.example.com/atom.xml": (ATOM, "application/atom+xml")})
		[post] = get_source({"type": "feed", "url": "https://blog.example.com/atom.xml"}).get_records()
		self.assertEqual(post.source_url, "https://blog.example.com/notes/atom-post.html")
		self.assertEqual(post.entry_slug, "atom-post")
		self.assertIn("<p>Inline</p>", post.values["body"])


ATOM_AUTHORS = """<feed xmlns="http://www.w3.org/2005/Atom"><title>Jane</title><author><name>Jane Doe</name></author>
<entry><title>Own</title><link href="/own"/><author><name>Guest</name></author><summary>Text</summary></entry>
<entry><title>Inherited</title><link href="/inherited"/><summary>Text</summary></entry>
</feed>"""


class TestFeedAuthor(IntegrationTestCase):
	def test_an_atom_entry_with_no_author_has_the_feeds(self):
		serve(self, {"https://blog.example.com/atom.xml": (ATOM_AUTHORS, "application/atom+xml")})
		posts = get_source({"type": "feed", "url": "https://blog.example.com/atom.xml"}).get_records()
		self.assertEqual([post.values["author"] for post in posts], ["Guest", "Jane Doe"])


NO_COVER_RSS = """<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>
<item><title>Lead</title><link>https://blog.example.com/lead/</link><content:encoded><![CDATA[<figure><img src="https://blog.example.com/hero.png"></figure><p>Text</p>]]></content:encoded></item>
<item><title>Inline</title><link>https://blog.example.com/inline/</link><content:encoded><![CDATA[<p>Text first</p><figure><img src="https://blog.example.com/inside.png"></figure>]]></content:encoded></item>
</channel></rss>"""


class TestFeedCover(IntegrationTestCase):
	"""A feed with no cover tag, as Medium's: the post's first image is its cover."""

	def test_the_first_image_is_the_cover_and_a_lead_image_leaves_the_body(self):
		serve(self, {"https://blog.example.com/feed": (NO_COVER_RSS, "application/rss+xml")})
		lead, inline = get_source({"type": "feed", "url": "https://blog.example.com/feed"}).get_records()

		self.assertEqual(lead.values["cover_image"], "https://blog.example.com/hero.png")
		self.assertNotIn("hero.png", lead.values["body"])
		# an image after the text stays in the body, so the post reads as it did
		self.assertEqual(inline.values["cover_image"], "https://blog.example.com/inside.png")
		self.assertIn("inside.png", inline.values["body"])


class TestScrapedSite(IntegrationTestCase):
	def setUp(self):
		self.session = serve(
			self,
			{
				"https://blog.example.com/": (INDEX, "text/html"),
				"https://blog.example.com/page/2": (INDEX_2, "text/html"),
				"https://blog.example.com/p/one": (post_page("One"), "text/html"),
				"https://blog.example.com/p/three": (post_page("Three"), "text/html"),
			},
		)

	def test_follows_the_next_page_and_reads_each_post_once(self):
		source = get_source(RECIPE)
		posts = list(source.get_records())
		self.assertEqual([post.title for post in posts], ["One", "Three"])
		self.assertEqual(posts[0].values["body"].strip(), "<p>About One</p>")
		self.assertEqual(posts[0].values["cover_image"], "/One.png")
		self.assertEqual(posts[0].values["published_on"].date().isoformat(), "2024-05-06")
		self.assertEqual([column.name for column in source.columns], ["body", "published_on", "cover_image"])
		# /p/two answers 404, and the import goes on without it
		self.assertEqual(len(source.failures), 1)
		self.assertIn("https://blog.example.com/p/two", source.failures[0])
		self.assertEqual(self.session.requested.count("https://blog.example.com/p/one"), 1)

	def test_refuses_a_bad_recipe(self):
		for change in (
			{"fields": {"title": "h1"}},
			{"post_links": "article >> a"},
			{"fields": {**RECIPE["fields"], "rating": ".stars"}},
			{"max_pages": 500},
		):
			with self.subTest(change=change), self.assertRaises(frappe.ValidationError):
				get_source({**RECIPE, **change})


class TestImportedRecord(IntegrationTestCase):
	def test_slug_comes_from_the_post_url(self):
		for url, slug in (
			("https://blog.example.com/posts/hello-world/", "hello-world"),
			("https://blog.example.com/2024/hello.html", "hello"),
			("https://blog.example.com/notes/first/index.html", "first"),
			("https://blog.example.com/", "my-title"),
		):
			with self.subTest(url=url):
				self.assertEqual(ImportedRecord(title="My Title", source_url=url).entry_slug, slug)
