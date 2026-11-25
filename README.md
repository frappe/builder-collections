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

### Import

Imports entries into an owned collection, from a blog or website (by its feed, or by its pages when it has none), a CSV, a WordPress export or a Medium export. Each record becomes a draft entry, and the app copies the images to the site. An entry whose slug the collection has is skipped, or updated if you choose.

The import checks before it starts. A required field needs a column or one value for every entry. A reference, such as an author, matches entries by title. For a name with no entry, you choose: create the entry, or use one entry for all.

Pick **Import…** in the More menu (⋯) of the Collections list or of a collection. For a website with no feed, the import works out where each post's parts are. If it gets them wrong, give Bob the site's address in the dashboard chat, and approve the import that Bob proposes. The header shows the imports while they run. Past imports are under **Import History** in the same menus.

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
