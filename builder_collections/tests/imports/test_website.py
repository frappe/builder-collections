"""A site with no feed, whose recipe the import works out from its pages, as Bob would write it."""

from builder_collections import api
from builder_collections.tests.fixtures import CollectionsTestCase
from builder_collections.tests.imports.fake_web import serve

INDEX = """<html><body><nav><a class="nav" href="/about">About</a><a class="nav" href="/contact">Contact</a></nav>
<ul><li><article><a class="card" href="/posts/first">First</a></article></li>
<li><article><a class="card" href="/posts/second">Second</a></article></li>
<li><article><a class="card" href="/posts/locked">Locked</a></article></li></ul></body></html>"""


def post_page(title: str, paragraphs: int = 3) -> str:
	text = "".join(f"<p>{title} part {number}</p>" for number in range(paragraphs))
	return f"""<html><head><meta property="og:description" content="About {title}"><meta name="author" content="Jane Doe">
	<meta property="og:image" content="https://site.example.com/{title}.png"></head><body><nav><p>Menu</p></nav>
	<article><header><h1>{title}</h1><time datetime="2026-05-30">May 30</time></header>
	<div class="prose">{text}</div></article></body></html>"""


LOCKED = """<html><body><article><h1>Locked</h1><p>Enter the password.</p></article></body></html>"""


class TestWebsite(CollectionsTestCase):
	def setUp(self):
		super().setUp()
		serve(
			self,
			{
				"https://site.example.com/": (INDEX, "text/html"),
				"https://site.example.com/posts/first": (post_page("First"), "text/html"),
				"https://site.example.com/posts/second": (post_page("Second"), "text/html"),
				"https://site.example.com/posts/locked": (LOCKED, "text/html"),
			},
		)

	def test_the_recipe_comes_from_the_largest_link_group_and_the_first_post(self):
		preview = api.preview_import({"type": "feed", "url": "https://site.example.com/"})

		self.assertEqual(
			preview["source"],
			{
				"type": "scrape",
				"index_url": "https://site.example.com/",
				"post_links": "li article a.card",
				"fields": {
					"title": "h1",
					"body": "article div.prose",
					"published_on": "article header time@datetime",
					"excerpt": "meta[property='og:description']@content",
					"cover_image": "meta[property='og:image']@content",
					"author": "meta[name='author']@content",
				},
			},
		)
		self.assertEqual([record["title"] for record in preview["sample_records"]], ["First", "Second"])
		self.assertEqual(
			preview["sample_records"][0]["values"]["body"]["text"], "First part 0 First part 1 First part 2"
		)

	def test_a_page_with_no_post_text_is_left_out(self):
		"""A post that needs a password shows a page with a title and no text where the recipe looks."""
		preview = api.preview_import({"type": "feed", "url": "https://site.example.com/"})

		self.assertIn("https://site.example.com/posts/locked", preview["failures"][0])
		self.assertIn("sign-in", preview["failures"][0])

	def test_a_post_that_opens_with_its_own_image_has_it_as_its_cover(self):
		"""Not the share image, which a site may draw for each post."""
		post = """<html><head><meta property="og:image" content="https://card.example.com/posts/a/opengraph-image?1">
		</head><body><article><h1>A</h1><div class="prose"><p><img src="https://card.example.com/a.jpg"></p>
		<p>One</p><p>Two</p><p>Three</p></div></article></body></html>"""
		index = """<html><body><ul><li><a class="card" href="/posts/a">A</a></li>
		<li><a class="card" href="/posts/b">B</a></li></ul></body></html>"""
		serve(
			self,
			{
				"https://card.example.com/": (index, "text/html"),
				"https://card.example.com/posts/a": (post, "text/html"),
				"https://card.example.com/posts/b": (post, "text/html"),
			},
		)

		preview = api.preview_import({"type": "feed", "url": "https://card.example.com/"})

		self.assertNotIn("cover_image", preview["source"]["fields"])
		first = preview["sample_records"][0]["values"]
		self.assertEqual(first["cover_image"], "https://card.example.com/a.jpg")
		self.assertEqual(first["body"]["images"], 0)

	def test_a_feed_of_summaries_reads_each_post_from_its_page(self):
		"""The address is typed bare. The feed lists the posts, and a post elsewhere goes to the log."""
		feed = """<feed xmlns="http://www.w3.org/2005/Atom"><title>Notes</title>
		<entry><title>First</title><link href="https://notes.example.com/posts/first"/><summary>About First</summary></entry>
		<entry><title>Elsewhere</title><link href="https://other.example.com/talk"/><summary>A talk</summary></entry>
		</feed>"""
		page = """<html><head><link rel="alternate" type="application/atom+xml" href="/feed.xml"></head>
		<body><a href="/posts/first">First</a></body></html>"""
		serve(
			self,
			{
				"https://notes.example.com": (page, "text/html"),
				"https://notes.example.com/feed.xml": (feed, "application/atom+xml"),
				"https://notes.example.com/posts/first": (post_page("First"), "text/html"),
				"https://other.example.com/talk": ("<html><body><p>Video</p></body></html>", "text/html"),
			},
		)

		preview = api.preview_import({"type": "feed", "url": "notes.example.com"})

		self.assertEqual(preview["source"]["body"], "article div.prose")
		# both items count, though only the samples read their pages
		self.assertEqual(preview["count"], 2)
		[first] = preview["sample_records"]
		self.assertEqual(first["values"]["body"]["text"], "First part 0 First part 1 First part 2")
		self.assertEqual(first["values"]["excerpt"], "About First")
		self.assertIn("https://other.example.com/talk", preview["failures"][0])
