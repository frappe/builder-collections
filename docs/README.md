# Builder Collections: implementation

These documents explain how the Builder Collections works, for the people who change it. The user guide is `builder_collections/plugin/DESCRIPTION.md`.

| Document | Covers |
| --- | --- |
| [collections.md](collections.md) | The data model: the two collection DocTypes, schemas, fields, references, the template page, roles, and the API |
| [pages.md](pages.md) | How pages get entries: the `builder_page_data` hook, Collection Lists, drafts and publishing, and the entry preview |
| [plugin.md](plugin.md) | The Builder plugin: the dashboard screens, the editor items, the data layer, live updates, and the build |
| [bob.md](bob.md) | What Bob, Builder's AI agent, can do in the app: tools, approvals, and context |
| [decisions.md](decisions.md) | The design decisions, with the options that were refused |
| [development.md](development.md) | How to run, test, build, and ship |

## The parts

The app is one Frappe app, `builder_collections`, with two parts.

1. **The Frappe app** (`builder_collections/`). It keeps collections, makes the DocTypes that hold their entries, and gives entries to pages through Builder's `builder_page_data` hook.
2. **The Builder plugin** (`builder_collections/plugin/`). A Vue plugin that runs inside Builder's editor. It adds a Collections view to the dashboard and collection items to the editor. The app ships it through Builder's `builder_plugins` hook.

The app needs the `builder` app. It has no Desk workspace and no apps-screen entry. All of its UI is in Builder.

## Words

The code and the UI use these words. Use them, and do not add synonyms.

| Word | Meaning |
| --- | --- |
| Collection | A set of entries of one kind, such as blog posts. A collection is named by the DocType that holds its entries, such as `Collection Blog Posts` |
| Owned collection | A collection whose DocType the app made and changes. A `Builder Collection` row |
| Mapped collection | A collection over a DocType that already exists, such as `ToDo`. Read-only in the app. A `Builder Mapped Collection` row |
| Entry | One record of a collection, as a full row |
| Field | A field of the collection's DocType that pages may show |
| Reference | A `Link` field to an entry of another collection |
| Multi-reference | A `Table MultiSelect` field to several entries of another collection |
| Template page | The Builder Page that shows one entry, at the collection's URL followed by `/:slug` |
| Collection List | A block on any page that lists a collection's entries |
| Schema | The object that reads, and for an owned collection changes, the DocType behind a collection |
| Page read | A read of entries for a page. It goes past the user's permissions, so it has strict rules |

## Where the code is

```
builder_collections/
  api.py                    whitelisted methods for the plugin
  hooks.py                  Builder hooks, Builder Page guards, role sync
  builder_collections/doctype/      Builder Collection, Builder Mapped Collection (+ its field child table)
  collections/              the model: registry, schema, template page, page reads, access
  agent/                    Bob's collection tools, approvals, and context
  patches/                  list settings for collections made before them
  tests/                    60 tests, run on a test site
  plugin/                   the Builder plugin (Vue)
    src/                    entry point, the Collections view, data layer (resources.ts), model (collections.ts)
    src/collection/         the collections list, the collection editor, Map a DocType
    src/entry/              a collection's entries, the entry form, the entry page preview
    src/list/               Desk-like list controls: rows, quick filter, filter, sort, empty state
    src/fields/             field editing and field inputs
    src/editor/             items for Builder's editor
    src/types/              type stubs for the modules Builder shares
```
