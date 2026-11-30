# Imports

An import copies records from another place into an owned collection. Each record becomes a draft entry. The code is in `builder_collections/imports/`, Bob's tools are in `agent/import_tools.py`, and one run is a `Builder Collection Import` record.

```
Source  →  records  →  Mapping  →  Check  →  Run (background)
```

Every source gives the same thing: columns, and records of values by column. So the mapping, the references, the check and the run are the same for a blog, a CSV and a platform's export.

## Sources

A source config is a dict with a `type`. `imports/sources/__init__.py` turns it into a source object.

| Type | Config | Columns |
| --- | --- | --- |
| `feed` | `{"type": "feed", "url": ...}`. The dialog also takes a blog's page, and `find_feed` reads its feed link | body, excerpt, cover image, published on, author, tags |
| `scrape` | `{"type": "scrape", "index_url", "post_links", "next_page", "max_pages", "fields"}`. Bob writes it, or the import works it out for a site with no feed | the recipe's fields: body, excerpt, published on, cover image, author, tags |
| `csv` | `{"type": "csv", "file_url": ...}`. The first row names the columns, and a Title column is required. An export's ID and audit columns are left out | one per column |
| `wordpress` | `{"type": "wordpress", "file_url": ...}`: the WXR file from Tools, then Export. Posts only, not pages, attachments or the trash | body, excerpt, cover image, published on, author, categories, tags |
| `medium` | `{"type": "medium", "file_url": ...}`: the ZIP from Medium's "Download your information". Drafts are left out | body, excerpt, cover image, published on, author |

**A site with no feed.** The dialog has one source for blogs and websites, and sends `{"type": "feed", "url": ...}`. `find_feed` looks for a feed: the address itself, a feed the page lists, or a usual path such as `/feed`. When it finds none, `imports/website.py` works out a scrape recipe from the page that lists the posts, as Bob does by hand: the largest group of links on that page are the posts. On the first post, the title is the `h1`, the text is the element with the most paragraphs, the date is the first `time@datetime`, and the excerpt and cover come from `og:description` and `og:image`. The check shows the first posts, so a wrong guess is seen before the import. A site whose layout the guess misses is for Bob.

A scraped page with no text where the recipe looks, such as a post that needs a password, is a failure in the log, not an empty entry. The sitemap is not used to find posts, as a sitemap can be out of date.

A file is uploaded as a private File, and `new_import` attaches it to the import, so it goes when the import goes.

A column has a kind: text, html, image, date, person or list. A record's slug is the source's own slug, else the last part of its URL, so an entry keeps the address readers know.

Medium keeps each response you wrote as a post, so responses come too, as with Ghost's Medium import. A feed with no cover tag, as Medium's, takes the post's first image as its cover. An image before any text is the post's lead image, so it also leaves the body, as a page shows the cover above the text. 1 by 1 tracking pixels are dropped from every body. An Atom entry with no author has the feed's author. A feed with summaries only gives summaries, and a WordPress post from the classic editor gets its paragraphs back.

## Mapping

`imports/mapping.py` maps each column to a field. It maps all columns by name first: the fieldname, the label, or a known other name, such as Content for body or Featured Image for cover image. Then it maps by type, but only for the kinds whose type is clear: html to Text Editor, image to Attach Image, date to Date. A person or a list could fit any reference, so it maps by name only. The dialog and Bob can change the map.

A new collection gets one field per column: Text Editor, Attach Image, Date, Data for a person, and Small Text for a list or text.

## References

A reference field (Link or Table MultiSelect) takes names from the source. `imports/references.py` finds the entry by title, slug or name, ignoring case. For a name with no entry, the import:

- creates the entry, when the field is in `create_missing` and the target collection needs nothing more than a title;
- uses the field's value in `defaults`, the same entry for every record;
- or leaves the field empty, when it is not required.

A reference's default is found the same way, so it can be a title. With the field in `create_missing`, a new name becomes one new entry, made once. The check returns each problem with its field, so the dialog shows it in that row. For a site with no feed, the recipe guess also reads an author from `<meta name="author">`, `article:author`, or a link marked `rel="author"`. Created entries are drafts. A CSV cell holds several names separated by `;`, or by `,` when it has no `;`, as an export writes them.

## The check

An import checks before it starts, so a gap fails it at once, not each entry in turn. `Importer.get_problems` refuses:

- a required field that no column fills and no default gives;
- a column that cannot fill its field, such as a date into a reference;
- a required reference whose names are missing, with no create and no default;
- creating entries in a collection that needs more than a title.

The dialog runs `check_import` after each change. Bob's `blog_import_start` runs the same check and declines with the problems, so Bob asks the user. `Builder Collection Import.validate` runs it again, so a bad import never reaches the queue. Required fields stay required for drafts too.

## The run

`run` goes on the `long` queue. For each record:

- An entry with the record's slug is skipped, or updated when the import updates. Updating changes the mapped fields and the title, and keeps the rest.
- Values are converted by the field's type. Images are copied to `Home/Builder Uploads` once each, links become absolute, and the HTML is sanitized. An address on this site, such as one in an export of entries, stays as it is.
- The counts and the log are committed after each record, with `notify`, so the dialog's status and log update live.
- A record that fails rolls back alone, with the images and entries it made, and the run goes on.

The status ends as Done, or Failed when the source itself fails. The log lists each failed record and each image that could not be copied.

## Limits

| Limit | Value |
| --- | --- |
| Index pages of a recipe | 10 by default, 50 at most |
| Posts of a recipe | 500 |
| CSV rows | 5,000 |
| Medium posts | 5,000, each up to 5 MB |
| Records a check reads | 5,000. A recipe's check reads 3, as each is a page to fetch |
| One page | 2 MB |
| One image | 10 MB |
| Time per request | 15 seconds |
| Wait between the pages of a recipe | 1 second |
| One run | 1 hour |

Every request goes through Builder's `public_session`, which refuses private addresses on every redirect.

## Who can import

The access roles, and System and Website Managers. An import only makes entries, so `sync_all_collections` gives the access roles `Builder Collection Import` as it gives them entries. `get_access` says `can_import`.

## The UI

- **Import…** in the More menu of the Collections list, and in a collection's More menu, which imports into that collection. The empty Collections list and an empty entries list have an Import button too.
- `collection/ImportDialog.vue`: 1. The source (Blog or website, CSV, WordPress or Medium), in a select with each source's icon and summary, and below it the blog's address or a drop zone for the file. 2. Map fields (`collection/ImportFieldMap.vue`, one `ImportFieldRow.vue` per field): field ← column, with the column's value in the first record under it. Rows that need the user come first, then mapped ones, then the fields no column fills. The order is set once, so rows do not jump. A row shows its own problem as a prompt. A reference with no column, or whose column leaves records empty, can take one entry for those records from `ImportReferencePicker.vue`, where a typed name becomes a new entry. A checkbox updates entries that already exist. 3. Review: the count, the first records, and the entries it will create. 4. Importing: a progress bar and the counts, live, with a note that the dialog can close while the import goes on in the background.
- A new source is one entry in `IMPORT_SOURCES` (`collection/importTypes.ts`) and one class in `imports/sources/`.
- `collection/ImportStatus.vue`: "N imports running" in the header, and a toast when one ends.
- `collection/ImportHistory.vue`: the latest imports, with their logs and Run again. The running button and the two More menus open it. A collection's menu shows only its imports.
