# Builder Collections: implementation

These documents explain how the Builder Collections works, for the people who change it. The user guide is `builder_collections/plugin/DESCRIPTION.md`.

| Document | Covers |
| --- | --- |
| [collections.md](collections.md) | The data model: the two collection DocTypes, schemas, fields, references, the template page, roles, and the API |
| [pages.md](pages.md) | How pages get entries: the `builder_page_data` hook, Collection Lists, drafts and publishing, and the entry preview |
| [plugin.md](plugin.md) | The Builder plugin: the dashboard screens, the editor items, the data layer, live updates, and the build |
| [bob.md](bob.md) | What Bob, Builder's AI agent, can do in the app: tools, approvals, and context |
| [imports.md](imports.md) | Imports: the sources (blog, CSV, WordPress, Medium), mapping, references, the check and the run |
| [decisions.md](decisions.md) | The design decisions, with the options that were refused |
| [development.md](development.md) | How to run, test, build, and ship |

## The parts

The app is one Frappe app, `builder_collections`, with two parts.

1. **The Frappe app** (`builder_collections/`). It keeps collections and their entries, and gives entries to pages through Builder's `builder_page_data` hook.
2. **The Builder plugin** (`builder_collections/plugin/`). A Vue plugin that runs inside Builder's editor. It adds a Collections view to the dashboard and collection items to the editor. The app ships it through Builder's `builder_plugins` hook.

The app needs the `builder` app. It has no Desk workspace and no apps-screen entry. All of its UI is in Builder.

## Words

The code and the UI use these words. Use them, and do not add synonyms.

| Word | Meaning |
| --- | --- |
| Collection | A set of entries of one kind, such as blog posts. An owned collection is named `Collection <label>`, such as `Collection Blog Posts`. A mapped one is named by its DocType |
| Owned collection | A collection whose fields and entries the app keeps. A `Builder Collection` row. Its entries are rows of `Builder Collection Entry` |
| Mapped collection | A collection over a DocType that already exists, such as `ToDo`. Read-only in the app. A `Builder Mapped Collection` row |
| Entry | One record of a collection, as a full row. An owned entry keeps its own fields in `data`, and callers see them flat |
| Field | A field of the collection that pages may show: a `Builder Collection Field` row, or a field of a mapped DocType |
| Reference | A field of type `Link` to an entry of another collection |
| Multi-reference | A field of type `Table MultiSelect` to several entries of another collection |
| Template page | The Builder Page that shows one entry, at the collection's URL followed by `/:slug` |
| Collection List | A block on any page that lists a collection's entries |
| Schema | The object that reads a collection's entries, and for an owned collection changes its fields |
| Page read | A read of entries for a page. It goes past the user's permissions, so it has strict rules |

## Where the code is

```
builder_collections/
  api.py                    whitelisted methods for the plugin: collections
  entries_api.py            whitelisted methods for the plugin: a collection's entries
  hooks.py                  Builder hooks, Builder Page guards, role sync
  builder_collections/doctype/      Builder Collection (+ Builder Collection Field), Builder Collection Entry,
                            Builder Mapped Collection (+ Builder Mapped Collection Field),
                            Builder Collection Import
  collections/              the model: registry, schema, entries, template page, page reads, access
  agent/                    Bob's collection and import tools, approvals, and context
  imports/                  imports: the sources, mapping, references, the check and the run
  patches/                  list settings, and the move of old collections into Builder Collection Entry
  tests/                    130 tests, run on a test site (tests/imports/ for imports)
  plugin/                   the Builder plugin (Vue)
    src/                    entry point, the Collections view, data layer (resources.ts), model (collections.ts)
    src/collection/         the collections list, the collection editor, Map a DocType
    src/entry/              a collection's entries, the entry form, the entry page preview
    src/list/               Desk-like list controls: rows, quick filter, filter, sort, empty state
    src/fields/             field editing and field inputs
    src/editor/             items for Builder's editor
    src/types/              type stubs for the modules Builder shares
```
