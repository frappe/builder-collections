"""A stand-in for Builder's public_session that serves pages from a dict. A URL not in it answers 404."""

from unittest.mock import patch

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


class FakeResponse:
	def __init__(self, url: str, body: bytes = b"", content_type: str = "text/html", status_code: int = 200):
		self.url = url
		self.body = body
		self.status_code = status_code
		self.headers = {"content-type": content_type}

	def iter_content(self, chunk_size: int):
		for start in range(0, len(self.body), chunk_size):
			yield self.body[start : start + chunk_size]

	def close(self) -> None:
		pass


class FakeSession:
	def __init__(self, pages: dict[str, tuple[str | bytes, str]]):
		self.pages = pages
		self.requested: list[str] = []

	def get(self, url: str, **kwargs) -> FakeResponse:
		self.requested.append(url)
		if url not in self.pages:
			return FakeResponse(url, status_code=404)
		body, content_type = self.pages[url]
		return FakeResponse(url, body.encode() if isinstance(body, str) else body, content_type)


def serve(test, pages: dict[str, tuple[str | bytes, str]]) -> FakeSession:
	"""Serves `pages` for the rest of the test, with no wait between scrape requests."""
	session = FakeSession(pages)
	for target, value in (
		("builder_collections.blog_import.sources.base.public_session", lambda: session),
		("builder_collections.blog_import.sources.scrape.ScrapedSite.request_delay", 0),
	):
		patcher = patch(target, value)
		patcher.start()
		test.addCleanup(patcher.stop)
	return session
