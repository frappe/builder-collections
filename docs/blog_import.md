# Blog import

The blog import copies the posts of another site into an owned collection. Each post becomes a draft entry. The code is in `builder_collections/blog_import/`, Bob's tools are in `agent/import_tools.py`, and one run is a `Builder Collection Import` record.

## The flow

1. **Find the source.** Bob calls `blog_import_inspect_page` on the blog's index page. The answer lists the page's feeds, groups of post links with a CSS selector each, next page links, meta tags and time tags. If the page lists a feed, Bob tries the feed first. If not, Bob inspects one post page too, and writes a scrape recipe.
2. **Try the source.** Bob calls `blog_import_try_source`. It reads the first 3 posts as the import would, and shows the title, slug, date, cover, and the start of the body. Bob fixes the selectors until every sample is right.
3. **Pick the collection.** The collection must be owned, with a Text Editor field for the body. Attach Image and Date fields take the cover and the date. The field map sends each post field to the first collection field of a fitting type, unless Bob gives a map.
4. **Ask the user.** Bob calls `blog_import_start`. It checks the source, the collection and the field map, and the user's create permission on both DocTypes. Then it shows an approval card.
5. **Start the run.** On approval, `apply_start_import` inserts a `Builder Collection Import` record as the user. Its `validate` checks the source and the field map again. Its `after_insert` puts `run` on the `long` queue, after the commit.
6. **Run.** `run` sets the status to Running and reads the posts one at a time. For each post:
   - A post whose slug the collection already has is skipped.
   - The importer copies the cover image and each body image to `Home/Builder Uploads`, and puts the site's URL in their place. Body links become absolute, and the body HTML is sanitized.
   - `new_entry` saves the post as a draft entry. The entry's `on_update` attaches the cover image to the entry.
   - The counts are committed after each post, so the record shows progress.
   - A post that fails rolls back alone, with the images it copied, and the run goes on.
7. **Finish.** The status becomes Done, or Failed when the source itself fails, such as a feed that answers 404. The log lists each failed post and each image that could not be copied.

Without Bob, a manager starts at step 5: make a `Builder Collection Import` record in Desk with a collection and a source.

## Sources

A source is a dict with a `type`. `blog_import/sources/__init__.py` turns it into a source object.

| Type | Config | Reads |
| --- | --- | --- |
| `feed` | `{"type": "feed", "url": ...}` | An RSS or Atom feed. The body is the first of `content:encoded`, `content`, `description` and `summary`, so a feed with summaries only gives summaries. The cover comes from the item's `media:` or `enclosure` image tags |
| `scrape` | `{"type": "scrape", "index_url", "post_links", "next_page", "max_pages", "fields"}` | Index pages, then each post page. `fields` maps `title`, `body`, `published_on` and `cover_image` to CSS selectors. A selector that ends with `@attribute` reads that attribute |

A post's slug is the last part of its own URL, so the entry keeps the address that readers know.

## Limits

| Limit | Value |
| --- | --- |
| Index pages of a recipe | 10 by default, 50 at most |
| Posts of a recipe | 500 |
| One page | 2 MB |
| One image | 10 MB |
| Time per request | 15 seconds |
| Wait between the pages of a recipe | 1 second |
| One run | 1 hour, on the `long` queue |

Every request goes through Builder's `public_session`, which refuses private addresses on every redirect.

## Images

- A copied image is a public File in `Home/Builder Uploads`. Frappe gives files with the same content one URL.
- An image that cannot be copied keeps its remote URL, and the log names it. For a cover, Frappe then makes a File row for the remote URL when it attaches it.
- The cover is attached to the entry and is deleted with it. Body images are not attached, as Frappe does not attach images inside rich text.

## Who can import

A System Manager or a Website Manager. The access roles of collections do not reach `Builder Collection Import`.
