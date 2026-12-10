# Bob and collections

Bob is Builder's AI agent. The app gives Bob tools for collections and entries, and tells Bob how collections work. The code is in `builder_collections/agent/`.

Bob has two chats:

- **The dashboard chat** has no page. It is Builder's `AIChatPanel`, which any plugin can use. On Collections screens it docks on the right (`BobPanel.vue`), and the spark button in `CollectionsHeader.vue` opens it. A user's chats are the same in every plugin.
- **The editor chat** is the editor's Chat tab, on the open page. On a template page, Bob also learns which collection the page shows.

The button shows to a user who may write Builder Pages (`get_access().can_chat`), because Builder's chat asks for that.

## The workspace

The app gives Bob one workspace, `CollectionsWorkspace` in `agent/workspace.py`, through Builder's `builder_agent_workspace` hook:

```python
builder_agent_workspace = "builder_collections.agent.workspace.CollectionsWorkspace"
```

It works at two levels:

| Level | When | Gives |
| --- | --- | --- |
| Installed | Every turn, at every home | `get_tools` adds the `collections_` tools to Bob's registry. `get_guide` gives the text that Bob reads with each turn |
| Open | A chat at the Collections home | The open collection and entry, in words (see [What the user is looking at](#what-the-user-is-looking-at)) |

It subclasses Builder's `PageWorkspace`, so Bob keeps `work_on_page` and the page tools at the Collections home. The home picks the workspace on every turn, so a workspace without them could not change a page.

The hook is on Builder's `plugin-bob-no-job-shims` branch. The dashboard chat, `work_on_page` and `AIChatPanel` are on Builder's `plugin-dashboard-chat` branch. Without them the plugin does not load, because `builder` has no `AIChatPanel` to import.

## The tools

`agent/tools.py` lists the tools. Each is a Builder `Tool` with a `label`, the two lines the chat shows for the step (while running, once done).

| Tool | Side | Does |
| --- | --- | --- |
| `collections_list` | server | Every collection: name, label, url, source (`owned` or `mapped`), template page |
| `collections_get` | server | One collection with its fields |
| `collections_create` | server | Makes an owned collection with its fields. Runs at once |
| `collections_change_fields` | terminal | Adds, changes and removes fields. Runs at once, unless it removes fields |
| `collections_delete` | terminal | Proposes a delete. The user approves it |
| `collections_map_doctype` | server | Maps a DocType. Managers only. Runs at once |
| `collections_list_entries` | server | Entries, newest first, in collection words, with filters and sort |
| `collections_get_entry` | server | One entry with all its fields |
| `collections_save_entry` | server | Creates or changes an owned entry. Runs at once |
| `collections_delete_entries` | terminal | Proposes a delete. The user approves it |
| `blog_import_inspect_page` | server | Reads one page of a blog: its feeds, groups of post links, next page links, meta and time tags |
| `blog_import_try_source` | server | Reads the first 3 posts of a feed or a scrape recipe, as the import would |
| `blog_import_start` | terminal | Runs the import's check, then proposes the import. The user approves it. A problem, such as a required author with no entry, declines with the problem, so Bob asks the user for `defaults` or `create_missing` |

A **server** tool runs its handler and gives the result to Bob. A **terminal** tool can end the turn with a card for the user to approve. A terminal tool may also return a string, so it acts at once when no approval is needed.

### The approval rule

Only what deletes data needs approval. Everything else runs at once.

| Needs approval | Runs at once |
| --- | --- |
| Delete a collection | Create a collection |
| Remove fields, with their values | Add or change fields |
| Delete entries | Map a DocType |
| Import a blog | |
| | Create or change an entry |

A tool that can need approval has a `needs_approval` function as well as its handler. In Bob's turn, Builder calls only `needs_approval`, which checks the call and returns a `PendingAction(summary, args)`, a text for Bob such as why it declined, or `None` when this call needs no approval. A card ends the turn, and the handler does not run. When the user approves, Builder calls the handler once, as the user, with the args the card saved. The card's kind is the tool's name. The `needs_approval` functions are the `request_` functions in `agent/collection_tools.py`, `agent/entry_tools.py` and `agent/import_tools.py`, and the handlers are in `agent/actions.py`. The args hold what the card shows, such as the entries that exist, not what Bob asked for. Each handler changes the data through the app's own API, so the same permission checks apply, and returns a line for the chat, such as "Deleted 3 entries."

### Tool rules

- **Permissions first.** A tool checks the user's permission before it proposes. If the user cannot do it, the tool returns `pending.not_permitted(...)`, so Bob explains instead of showing a card whose Apply would fail.
- **Refusals start with `DECLINED:`** and say why, such as a missing label or an unknown field type. Bob reads them and corrects the call.
- **Mapped collections are read-only.** `collections_save_entry` and `collections_change_fields` refuse them, because their records and fields change in Desk.
- **Collection words.** Entry tools use `title`, `slug` and `published`, whatever the DocType calls them. A multi-reference is a list of entry names, in and out.
- **The user's permissions.** Entry reads use `schema.get_entries(..., ignore_permissions=False)` and a permission check on the entry, not page reads. So Bob sees what the user sees, drafts included.
- **New slugs.** A new entry's slug follows its title unless given, as in the dashboard.
- **Limits.** `collections_list_entries` gives up to 100 entries.

## The context

`agent/context.py` `get_agent_context(page_id)`:

- **No page (the dashboard chat).** How to work with collections: use the `collections_` tools, not `create_doctype`, `seed_sample_data` or `run_python`, because a collection is more than a DocType. Start with `collections_list`. Only deletes need approval. Each collection's template page shows one entry, its blocks read `builder_collections.entry.<fieldname>`, and Bob changes it with `work_on_page`, then the page tools.
- **A template page.** The collection's label, its URL pattern, its fields, and the key pattern. Bob must write no page data script, because the app gives the entry.
- **Any other page.** Nothing.

### Working on a page that is not open

From the dashboard, Bob works on a page with Builder's `work_on_page` tool. The page becomes the turn's working page, as if it were open in the editor, with no canvas and no selected block:

- Every page tool works on it: `edit_page`, `generate_page` for an empty page, page scripts, page settings, the page data script, and `preview_page`, which reviews Bob's own work.
- Bob gets the page's outline and the collection's template page context.
- Edits apply at once. The turn keeps one revert snapshot. Revert restores that page on the server.
- A turn works on one page. The next turn hears which page the last one worked on.
- The page lists the chat, so opening the page in the editor carries on there.

## Live updates

Every change Bob makes reaches open screens without a reload:

- Collection and field changes send `list_update` for the collection row (see [plugin.md](plugin.md#live-updates)).
- Entry saves and deletes send `list_update` for `Builder Collection Entry`, as every Frappe save does.
- Page edits send `list_update` for the `Builder Page` through Builder's `notify_page_update`, so the entry preview renders again.

## What the user is looking at

`CollectionsView.vue` gives `BobPanel.vue` a `screenContext` function, and the panel sends its result with each message: `{collection, entry}` from the view's path. `entry` is left out on a new entry.

The browser only claims what is open. `CollectionScreen` in `agent/workspace.py` reads the collection with the user's permissions and tells it in words, such as "The user has the collection Blog Posts (Collection Blog Posts) open". It tells nothing for a name that is not a collection. `explained_screen` leaves `collection` and `entry` out of the screen's JSON, so Bob does not read them twice.

Not sent yet: an entry form's unsaved edits, and the template page's preview entry.

## Tests

`tests/test_agent.py` covers the tools: what runs at once, what proposes, the refusals, permissions, and the approved actions. Builder's own tests cover the hooks (`test_pending.py`, `test_agent_context.py`, `test_session_api.py`, `test_page_changes.py`).
