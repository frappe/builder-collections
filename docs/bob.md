# Bob and collections

Bob is Builder's AI agent. The app gives Bob tools for collections and entries, and tells Bob how collections work. The code is in `builder_collections/agent/`.

Bob can use collections from two places:

- **The dashboard chat.** A floating Bob button on every dashboard screen, Collections included. The chat has no page.
- **The editor chat**, on any page. On a template page, Bob also learns which collection the page shows.

## The Builder hooks

The app uses three Builder hooks. `builder_agent_context` is on Builder's `develop`. The other two, and the dashboard chat, are uncommitted Builder work on the `plugin-cms-dev` branch (see the handoff).

| Hook | Value | Does |
| --- | --- | --- |
| `builder_agent_tools` | `builder_collections.agent.tools.get_tools` | Adds the `collections_` tools to Bob's registry |
| `builder_agent_actions` | `collections_change_fields`, `collections_delete`, `collections_delete_entries` | The methods that run when the user approves a proposal |
| `builder_agent_context` | `builder_collections.agent.context.get_agent_context` | Text that Bob reads with each turn |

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

A **server** tool runs its handler and gives the result to Bob. A **terminal** tool can end the turn with a card for the user to approve. A terminal tool may also return a string, so it acts at once when no approval is needed.

### The approval rule

Only what deletes data asks first. Everything else runs at once.

| Asks first | Runs at once |
| --- | --- |
| Delete a collection | Create a collection |
| Remove fields, with their values | Add or change fields |
| Delete entries | Map a DocType |
| | Create or change an entry |

A proposal calls `pending.request_confirmation(ctx, kind, summary, payload)`. Builder saves the card with the turn and ends it. When the user approves, Builder calls the method for `kind` from `builder_agent_actions`. These methods are in `agent/actions.py`. Each runs as the user, through the app's own API, so the same permission checks apply. Each returns a line for the chat, such as "Deleted 3 entries."

### Tool rules

- **Permissions first.** A tool checks the user's permission before it proposes. If the user cannot do it, the tool returns `pending.not_permitted(...)`, so Bob explains instead of showing a card whose Apply would fail.
- **Refusals start with `DECLINED:`** and say why, such as a missing label or an unknown field type. Bob reads them and corrects the call.
- **Mapped collections are read-only.** `collections_save_entry` and `collections_change_fields` refuse them, because their records and fields change in Desk.
- **Collection words.** Entry tools use `title`, `slug` and `published`, whatever the DocType calls them. A multi-reference is a list of entry names, in and out (`to_doc_values` turns names into child rows).
- **The user's permissions.** Entry reads use `frappe.get_list` and `frappe.get_doc`, not page reads. So Bob sees what the user sees, drafts included.
- **New slugs.** A new entry's slug follows its title unless given, as in the dashboard.
- **Limits.** `collections_list_entries` gives up to 100 entries.

## The context

`agent/context.py` `get_agent_context(page_id)`:

- **No page (the dashboard chat).** How to work with collections: use the `collections_` tools, not `create_doctype`, `seed_sample_data` or `run_python`, because a collection is more than a DocType. Start with `collections_list`. Only deletes ask first. Each collection's template page shows one entry, its blocks read `builder_collections.entry.<fieldname>`, and Bob changes it with `read_page` and `edit_page`.
- **A template page.** The collection's label, its URL pattern, its fields, and the key pattern. Bob must write no page data script, because the app gives the entry.
- **Any other page.** Nothing.

### Template pages from the dashboard

Bob can change the template page from the dashboard chat. Builder's dashboard chat offers `edit_page` with a `page` argument (`Tool.any_page`). The changes go to the user on one card at the end of the turn. Builder refuses to build an empty page from the dashboard. A page is built from the page itself.

## Live updates

Every change Bob makes reaches open screens without a reload:

- Collection and field changes send `list_update` for the collection row (see [plugin.md](plugin.md#live-updates)).
- Entry saves and deletes send `list_update` for the entry's DocType, as every Frappe save does.
- Page edits send `list_update` for the `Builder Page` through Builder's `notify_page_update`, so the entry preview renders again.

## Not built: what the user is looking at

The dashboard chat does not know which collection or entry is open. A proposed Builder mechanism, not started:

1. A `useAgentContext(() => text)` composable in Builder. A component registers a provider on mount and removes it on unmount.
2. The chat calls the active providers when the user sends a message, and sends `view_context: [{ source, text }]` with the turn.
3. The server puts it after the chat history, under a heading such as "What the user is looking at". It labels it as a description of the screen, not instructions. Limits: about 1,000 characters per provider and 4,000 in total.
4. The composer shows a chip, so the user sees what Bob sees.

The app would call it in three places: the collection page, the entry form (with unsaved edits), and the template page's preview entry. `builder_agent_context` stays for fixed guidance.

## Tests

`tests/test_agent.py` covers the tools: what runs at once, what proposes, the refusals, permissions, and the approved actions. Builder's own tests cover the hooks (`test_pending.py`, `test_agent_context.py`, `test_session_api.py`, `test_page_changes.py`).
