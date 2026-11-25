### Builder Collections

Content collections for Frappe Builder pages.

A collection holds entries, such as blog posts. Each collection has one template page in Builder, at the collection URL followed by the entry's slug, such as `/blog/hello-world`. The page reads its entry as `builder_collections.entry.<field>`.

### Collections

- An **owned** collection makes its own DocType, with `title`, `slug`, and `published`, plus the fields you add.
- A **mapped** collection reads an existing DocType. You choose the fields that pages may show, and you edit its records in Desk.

The collection makes its template page and owns its URL. Change the URL in the collection. Builder refuses a route change or a delete on that page.

### Pages

- The live site shows published entries only. An address with no published entry gives a 404 page.
- The editor and Preview show drafts too. A template page with no slug in the editor shows the newest entry.

### Access

A System Manager or a Website Manager sets the access roles. These roles create collections and use every owned collection.

### Blog import

Imports the posts of a blog into an owned collection. Each post becomes a draft entry, and the app copies the post's images to the site. A post is skipped when the collection already has its slug, so a second import adds only the new posts.

- **Feed.** An RSS or Atom feed. Medium, Substack, Ghost, WordPress and most static site generators publish one.
- **Scrape recipe.** For a blog with no feed. Bob writes CSS selectors for the post links, the next index page, and the post fields. The server runs the recipe. Bob never copies the post text.

Ask Bob in the dashboard chat, and approve the import that Bob proposes. Or make a **Builder Collection Import** record in Desk with a collection and a source, such as `{"type": "feed", "url": "https://example.com/index.xml"}`. The import runs in the background, and the record shows the counts and a log. Only a System Manager or a Website Manager can import.

### Requirements

The `builder` app on the `app-plugins` branch or later, which has the `builder_page_data` hook.

### Installation

```bash
bench get-app https://github.com/stravo1/builder-collections --branch develop
bench install-app builder_collections
```

### Tests

```bash
bench --site <site> run-tests --app builder_collections
```

### License

mit
