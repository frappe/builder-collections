# Bob and collections

Bob is Builder's AI agent. The app gives Bob tools for collections and entries, and tells Bob how collections work. The code is in `builder_collections/agent/`.

Bob has two chats:

Builder has one Bob panel. In the editor it is the left panel's Chat tab, on the open page. On the dashboard, Collections screens included, it docks on the right. The Bob AI button in `CollectionsHeader.vue` opens and closes it there (`useBuilderStore().showBob`). A chat has no home: the same chats show on every screen, and each message carries the screen it was sent from.

The button shows to a user who may write Builder Pages (`get_access().can_chat`), because Builder's chat asks for that. On a template page, Bob also learns which collection the page shows.

## The workspace

The app gives Bob one workspace, `CollectionsWorkspace` in `agent/workspace.py`, through Builder's `builder_agent_workspace` hook:

```python
builder_agent_workspace = "builder_collections.agent.workspace.CollectionsWorkspace"
```

It works at two levels:

| Level | When | Gives |
| --- | --- | --- |
| The app | Every turn, at every home | `get_tools` adds the `collections_` tools to the tools Bob may call. `guide` (`GUIDE`) joins Bob's system prompt. `get_page_context` tells Bob the entry a template page shows |
| The app's screen | A chat at the Collections home | `screen_keys` and `get_screen_text`: the open collection and entry, in words (see [What the user is looking at](#what-the-user-is-looking-at)) |

It subclasses Builder's `AgentWorkspace`. It sets no `name`, so Bob cannot open it with `open_workspace`, and no tool sets `require_workspace`: every `collections_` tool runs in any turn. Every turn has Builder's own page workspace, so Bob keeps `open_workspace('builder/page', <page>)` and the page tools at the Collections home.

This needs Builder's `plugin-global-bob` branch (frappe/builder#1230, on #1228 and #1229).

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

`agent/context.py` gives Bob two things:

- **`GUIDE`, in every turn.** How to work with collections: use the `collections_` tools, not `create_doctype`, `seed_sample_data` or `run_python`, because a collection is more than a DocType. Start with `collections_list`. Only deletes need approval. Each collection's template page shows one entry, its blocks read `builder_collections.entry.<fieldname>`, and Bob changes it as any other page: `open_workspace('builder/page', <page>)`, then the page tools. Builder puts the guide under `## builder_collections` in Bob's system prompt.
- **`get_page_context`, on a template page.** The collection's label, its URL pattern, its fields, and the key pattern. Bob must write no page data script, because the app gives the entry. Any other page gets nothing.

### Working on a page that is not open

From a Collections screen, Bob opens a page with `open_workspace('builder/page', <page>)`. The page opens as if it were open in the editor, with no canvas and no selected block:

- Every page tool works on it: `edit_page`, `generate_page` for an empty page, page scripts, page settings, the page data script, and `preview_page`, which reviews Bob's own work.
- Bob gets the page's outline and the collection's template page context.
- Edits apply at once. Revert undoes the whole turn, on every page it changed.
- A turn can open several pages. Then each page tool names its page with `page`.
- The next turn hears which pages the last one worked on.

## Live updates

Every change Bob makes reaches open screens without a reload:

- Collection and field changes send `list_update` for the collection row (see [plugin.md](plugin.md#live-updates)).
- Entry saves and deletes send `list_update` for `Builder Collection Entry`, as every Frappe save does.
- Page edits send `list_update` for the `Builder Page` through Builder's `notify_page_update`, so the entry preview renders again.

## What the user is looking at

`CollectionsView.vue` calls Builder's `sharePluginScreen` with `{collection, entry}` from the view's path. `entry` is left out on a new entry. Builder sends this screen with each message to Bob. It also keeps a copy on the server, so agents outside Builder can read the screen while the chat is closed.

The browser only claims what is open. `CollectionsWorkspace.get_screen_text` in `agent/workspace.py` reads the collection with the user's permissions and tells it in words, such as "The user has the collection Blog Posts (Collection Blog Posts) open". It tells nothing for a name that is not a collection. The workspace lists `collection` and `entry` in its `screen_keys`. Builder refuses a screen with any other key.

Not sent yet: an entry form's unsaved edits, and the template page's preview entry.

## Tests

`tests/test_agent.py` covers the tools: what runs at once, what proposes, the refusals, permissions, and the approved actions. Builder's own tests cover the hooks (`test_pending.py`, `test_agent_context.py`, `test_session_api.py`, `test_page_changes.py`).
