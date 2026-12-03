# The Builder plugin

`builder_collections/plugin/` is a Vue plugin that runs inside Builder's editor app, with the access of the user who opens the editor. It is built with `frappe-builder-plugin-sdk`. The app ships it through `builder_plugins = ["plugin"]`, so installing the app installs the plugin.

| | |
| --- | --- |
| Name | `stravo1/builder-collections` (`manifest.json`) |
| Entry | `main.js`, built into `builder_collections/public/builder_plugins/plugin` (gitignored) |
| Shared by Builder | `builder`, `vue`, `pinia`, `frappe-ui`, `frappe-ui/editor`, `frappe-ui/list`. The build never bundles these |
| Bundled | `@framework/ui` list view modules and `vuedraggable` (see [The build](#the-build)) |

## What it registers

`src/main.ts` calls Builder's registries. All of them are on Builder's `develop`.

| Registry | Item | File |
| --- | --- | --- |
| `dashboardItems` | The `collections` view, "Collections" in the dashboard sidebar, at `/builder/dashboard/collections/<path>` | `CollectionsView.vue` |
| `blockTemplates` | "Collection List" in the Collections group | `editor/index.ts` |
| `blockTemplates` | "Entry Details" in the Collections group, on a template page only | `editor/templatePage.ts` |
| `blockTemplates` | One template per field in a "Fields" group, on a template page only | `editor/templatePage.ts` |
| `propertySections` | "Collection List" options at the top of the right panel, when a list is selected | `editor/index.ts` |
| `leftPanelTabs` | The Entry panel, on a template page only | `editor/EntryPanel.vue` |
| `setOpenHandler` | "Open" on the plugin goes to the Collections view | `main.ts` |

It also imports Builder's `confirm` from `builder/internal/utils/helpers`. That is a private module, so a Builder change can break it without notice.

## The dashboard view

`CollectionsView.vue` picks the screen from the path that Builder gives it. `navigate(path)` goes to `/dashboard/collections/<path>`, so each screen has its own address and the back button works.

| Path | Screen |
| --- | --- |
| `[]` | `collection/CollectionList.vue` |
| `["new"]` | `collection/CollectionEditor.vue`, for a new collection |
| `["map"]` | `collection/MapDoctypeForm.vue` |
| `[collection]` | `entry/CollectionPage.vue` with `entry/EntryList.vue` |
| `[collection, "settings"]` | `collection/CollectionEditor.vue`, for a saved collection |
| `[collection, "entries", name or "new"]` | `entry/EntryForm.vue` |

`CollectionsHeader.vue` is the toolbar of every screen: crumbs on the left, actions on the right, as Builder's dashboard toolbar. Its spark button opens `BobPanel.vue`, Bob's chat docked on the right of every screen (see [bob.md](bob.md)). `bob.ts` owns whether it is open. `paneWidth.ts` (`usePaneWidth`) keeps the width of the panel, and of the entry form beside the preview.

### Collections list

- `list/RecordList.vue` looks like Frappe's list: a sticky header, full-width row dividers, and the count in a footer. A click with a modifier key opens the row in a new tab.
- The registry gives every collection at once, so the list filters and sorts in the browser (`list/filters.ts` `matchesCondition`).
- Controls are copies of Desk's: `list/QuickFilter.vue`, a Source select (Any, Owned, Mapped), `list/FilterButton.vue` and `list/SortButton.vue`. Frappe's own controls cannot be used, because this list joins two DocTypes.
- "New Collection" is Desk's split Add button. Its chevron offers "Map a DocType" to managers (`get_access().is_manager`). A More menu (⋯) beside it offers "Import…" and "Import History" to a user who may import (`get_access().can_import`).

### Import

See [imports.md](imports.md). `collection/ImportDialog.vue` is one Dialog with four steps, as in frappe-ui's "New project setup" example: the source (a `Select`, and the address or a file drop zone in Builder's dashed style), the fields (`collection/ImportFieldMap.vue`), the check, and started. Each change to the mapping runs `check_import` again. `collection/ImportStatus.vue` sits in `CollectionsHeader.vue`, so every Collections screen shows "2 imports running" while imports run, and a toast says when one ends. Past imports open from **Import History** in the More menu of the Collections list, or of a collection for its own imports, in `collection/ImportHistory.vue`. `importsResource` reads `Builder Collection Import` through Frappe's own list method, and `onListUpdate` reloads it.

### Collection editor

`collection/CollectionEditor.vue` copies Desk's DocType form builder. Desk's own form builder cannot be imported, because it is a Desk bundle on a Pinia store and `frm`.

- Two tabs. **Fields** shows the fields as the entry form shows them, in rounded cards (`fields/FieldList.vue`). **Settings** holds the name, the address and Delete Collection. A new collection opens on Settings.
- A card's label is an inline input. An empty label shows "No Label (Type)" in amber, and Save stays disabled.
- A card has only a drag handle: always on the selected card, on hover otherwise. Title and Slug stay first.
- **Add Field** opens `fields/FieldTypeMenu.vue`, a searchable `Combobox`. The new field is selected and its label gets the cursor.
- The right column (`fields/FieldSettings.vue`) edits the selected field: label, required, the quick filter, and the collection a reference links to. Delete Field or Discard is here too.
- **Show Preview** swaps the cards for `collection/EntryPreview.vue`, the entry form with disabled inputs.
- `collection/collectionDraft.ts` (`useCollectionDraft`) keeps every edit until Save. A new collection is made in one `create_collection` call. A saved one sends only what changed: `update_collection`, then one `update_fields` with `add`, `change`, `remove` and `order`. New fields carry a `key`, so `order` can name them before they have a fieldname.
- A mapped collection's fields only show. They change in Desk.

### Map a DocType

`collection/MapDoctypeForm.vue` is a page, not a dialog. It asks for the DocType, a name, a URL, the fields pages may show, the slug field (`name` or a unique field) and the published field (a Check, or none so the app adds `collection_published`). Then it calls `map_doctype`.

### Entries list

`entry/EntryList.vue` uses Frappe's list view from `@framework/ui`: `useListView`, `QuickFilter`, `Filter`, `SortBy`, `ColumnSettings`, `List` and `ListFooter`. The columns and quick filters come from the DocType's meta, as on Desk.

- **Meta of an owned collection.** It has no DocType. The list view reads a DocType's meta through a frappe-ui resource cached under `["Meta", doctype]`, and a resource asked for again by its key is the same object. So `seedEntryMeta(collection)` makes that resource first, from `entries_api.get_entry_meta`, and the list view reads it. This depends on the cache key inside `@framework/ui` (`composables/useDoctypeMeta.ts`). If that key changes, the list loses its columns and filters.
- **Rows.** `getEntriesResource` is a list resource whose `url` is `entries_api.get_entries`, for owned and mapped collections alike. The count is `entries_api.get_entry_count`.
- **Reference filters.** A reference's Filter and quick filter search `Builder Collection Entry` through Frappe's `search_link`, by title. The search is not limited to the target collection, as `search_link` has no way to ask for that.

- **Saved layout.** `entry/entryListView.ts` (`useEntryListView`) saves the sort, and the columns once the user changes them, in Frappe's user settings under the key `builder_collections`. Desk keeps its own keys there. Filters are not saved, so a list never opens on old filters that hide entries. Default columns are not saved, so fields added later still show.
- **Status.** A select (Any status, Published, Draft) before the quick filters. Frappe shows a Check quick filter as a box, which cannot ask for drafts. The select writes `published equals Yes/No` into the same filter list, so the Filter count and Clear All cover it.
- **Quick filters.** Each field's "In Standard Filter". Title always has it, and a reference starts with it. An owned collection hides Frappe's "Name" filter, because the name is a hash.
- **References** show the target entry's title, not its name (`useReferenceTitles`, one `name in` query per reference column). A mapped target has no title, so it keeps the name.
- **Images** show as small thumbnails.
- **Loading.** A spinner in the empty slot until the first answer. No skeletons.
- **Actions.** While rows are selected, the header shows an Actions menu in place of New Entry, as Desk does. Edit (`entry/BulkEdit.vue`, a dialog), Export (a CSV) and Delete (after Builder's `confirm`). An owned collection uses `entries_api.update_entries`, `export_entries` and `delete_entries`. A mapped one uses Frappe's `submit_cancel_or_update_docs`, `export_query` and `delete_items`. A multi-reference cannot be bulk edited. An empty value clears the field after a warning, except on a required field or a Check, which need a value.
- **Import.** An empty collection has an Import button, and the collection's More menu has Import…. Both open the import dialog for this collection. See [imports.md](imports.md).
- A mapped collection's main button is "Open in Desk".

### Entry form

`entry/EntryForm.vue` edits one entry with `fields/FieldInput.vue`, which picks an input per field type:

| Field type | Input |
| --- | --- |
| Text Editor | `fields/RichTextInput.vue`: frappe-ui's TipTap editor from `frappe-ui/editor`. Images upload |
| Attach Image | `fields/ImageInput.vue`: Builder's image picker look. Drop or pick a file. Upload, Replace and Remove |
| Link | A searchable `Combobox` of the target's entries |
| Table MultiSelect | A `MultiSelect` of the target's entries. The value is a list of entry names |
| Others | `FormControl` of the matching type |

- Uploads use frappe-ui `upload()` as public files in `Home/Builder Uploads`, through Frappe's `upload_file`. So access roles without Builder Page write can upload.
- `entry/entryDraft.ts` (`useEntryDraft`) owns load, edit and save. The dashboard form and the editor's Entry panel both use it. A new entry's slug follows its title until the user types a slug. A fresher copy from the server replaces the form only until the first edit.
- `saveShortcut.ts`: Cmd+S (Ctrl+S) saves while Save could be clicked. It works on the entry form, the collection editor and Map a DocType.
- The Actions menu has Show Preview, Edit Template Page and Delete.
- **Edit Template Page** opens the editor at `/page/<template>?slug=<saved slug>` with `window.open`. The new tab gets a copy of this tab's sessionStorage, so a dev plugin loads there too.

### Entry page preview

`entry/EntryPagePreview.vue` shows the template page with the form's values, before Save. It calls `get_entry_preview_html` 400 ms after typing stops (see [pages.md](pages.md#the-entry-preview)).

- Devices: Desktop 1400x875, Tablet 800x1067, Mobile 420x910, scaled to fit, and Fill (the default), which gives the page the whole pane.
- The device buttons sit in a floating toolbar, as in Builder's preview. After a divider, a pencil opens the template page in the editor and an eye hides the preview, as Edit Template Page and Hide Preview do in the Actions menu. A new entry has no pencil.
- A slower answer to an older edit never replaces a newer one. The frame keeps its scroll position across renders.
- The form and the preview split with a divider that uses pointer capture, so the iframe cannot take the drag. localStorage keeps the width, and the on or off choice for each collection. The preview starts hidden in every collection.
- It renders again when the template page or any Builder Component changes.

## The editor items

### Template page

`editor/templatePage.ts`, through `useTemplateCollection()`, which finds the collection whose `template_page` is the open page.

- **Entry Details** and the **Fields** group (see [pages.md](pages.md#template-page-blocks)).
- A new template page already has Entry Details, from the server (see [pages.md](pages.md#template-page-blocks)). `editor/entryBlocks.ts` and `collections/template_page.py` build the same block, so a change goes in both.
- **The page's entry** (`editor/pageEntry.ts`, `usePageEntry`). It runs from the plugin's install, so it needs no open panel. It loads the 200 newest entries, drafts included. With no slug, or a slug whose entry is gone, it picks the newest entry. A slug is called gone only when the list holds every entry, so an older pick is never replaced. It sets the slug with `pageStore.setRouteVariable("slug", ...)`, as Builder's URL Variables do, so the canvas reloads its data.
- **Entry panel** (`editor/EntryPanel.vue`). A lazy left panel tab with a picker of those entries. Another page has no Entry tab, so the plugin goes back to Layers there.
- **Edit entry.** Below the picker, `editor/EntryPanelForm.vue` has the same inputs as the dashboard. After Save, a changed slug moves the page, or else the page data reloads. A mapped collection has Edit in Desk. The form follows the page while it has no unsaved edits. Picking another entry, or opening another page in the editor, asks before it discards edits. The dashboard does not ask, because Builder keeps the editor alive. Cmd+S stays Builder's Save Version.

### Collection List

`editor/index.ts`, `editor/entryLists.ts`, `editor/CollectionListOptions.vue`, `editor/entryBlocks.ts`.

- A new list uses the first collection, so it has entries at once. It shows the first image, the title and the first short text, in a grid of 6.
- The options: Collection, Fields (in the collection's field order), Layout (Grid or Table), Items (1 to 200) and Filters (the dashboard's Filter popover). Each row is Builder's `BasePropertyControl`, so it lines up with Builder's sections.
- A grid is a repeater of cards. Each card links to the entry's `url`. A table is a wrapper with a header row and a `Rows` repeater, and each row stacks on a phone.
- A changed list gets its entries through `get_list_entries` (drafts included). The plugin writes them into `pageStore.pageData.builder_collections.lists`, under a new key, so the canvas shows them without a reload.
- Another collection or layout makes the list's blocks again, so custom card styles go. Items and Filters keep the blocks and their styles.
- Fields swaps only the card, or the table's header and row, with `new Block`. `addChild` would put a new text block in edit mode and select it, which closes the field picker.

## The data layer

`src/resources.ts`. Every request is a frappe-ui resource with a cache key that starts with `builder_collections`. The cache is the editor's own frappe-ui cache. Asking for a resource again gives the same object with the data it last had, and it fetches again in the background. So a screen shows its last data at once, then updates.

| Resource | Key |
| --- | --- |
| `collectionsResource` | `collections` |
| `getFieldsResource(collection)` | `fields, <collection>` |
| `getEntriesResource(collection)` | `entries, <collection>` (a list resource on `entries_api.get_entries`) |
| `getCountResource`, `getEntryResource`, `getReferencesResource` | `count`, `entry`, `references` |
| `seedEntryMeta(collection)` | `Meta, <collection>`, the key of Frappe's list view |
| `getListEntriesResource(options)` | `list, <collection>, <limit>, <filters>` |
| `accessResource`, `getMappableDoctypesResource`, `getDoctypeFieldsResource` | `access`, `mappable-doctypes`, `doctype-fields` |

When a resource depends on a value, such as the open collection, get it with `useResourceFor(() => value, getSomeResource)`. It makes the resource in a watcher, because making one inside a computed changes what the computed reads.

`callMethod(method, params)` calls a method of `api.py`, and `callEntriesMethod(method, params)` one of `entries_api.py`, for a write or a one-off read. All requests go through `resources.ts`.

### Live updates

`onListUpdate(doctypes, callback)` calls back with the names of changed records while the calling component is mounted. Frappe sends `list_update` to each DocType's room after a save or a delete, so every change counts: from Bob, from Desk, or from another tab. A burst, such as an import, comes as one call after 300 ms.

- It joins the rooms with `realtime.emit("doctype_subscribe", doctype)` on Builder's socket. It does not use the editor's own subscribe helper, which drops a second room asked for within a second. The rooms stay joined, because leaving one could stop another view on the same DocType.
- `useCollectionUpdates()` (in `CollectionsView.vue`) reloads the collections, and the fields and list meta of each changed collection that a view has loaded.
- Every owned collection's entries share one room, `Builder Collection Entry`, so an entries list reloads on a change to any owned entry. `getEntryDoctype(collection)` gives the room.

| Listener | Reloads on |
| --- | --- |
| `CollectionsView.vue` | `Builder Collection`, `Builder Mapped Collection` |
| `entry/EntryList.vue` | `Builder Collection Entry`, or a mapped collection's DocType |
| `entry/entryDraft.ts` | The open entry, until the first edit |
| `entry/EntryPagePreview.vue` | The template page (`Builder Page`), and any `Builder Component` |

## Style

- frappe-ui components and espresso tokens only. Builder's own screens are the model.
- Radii are numbered: `rounded-1` to `rounded-8`. The old names (`rounded`, `rounded-lg`) make no CSS, so the corners come out square.
- An inactive frappe-ui tab panel needs `data-[state=inactive]:hidden`, because a `flex` class overrides the `hidden` attribute.
- Lists that come from data use a searchable `Combobox`. Short fixed lists use `Select`.
- Check icon names against `lucide-static`.
- Check light and dark mode.

## The build

- **`@framework/ui`** is not on npm. `package.json` links it (`link:../../../frappe/ui`), as Builder does. `vite.config.ts` adds its `frameworkUI()` helper, and Tailwind scans `../../../frappe/ui/src`. These modules import only `vue` and `frappe-ui` at runtime, which Builder shares.
- **`vuedraggable`.** The field list and Frappe's column settings both use it. `frameworkUI({ dedupe: ["vuedraggable", "sortablejs"] })` keeps one copy. Its package points at a UMD build with core-js, so `vite.config.ts` aliases it to its ES source.
- **Types.** `tsconfig.json` `paths` sends `frappe-ui`, `frappe-ui/editor`, `frappe-ui/list` and `@framework/ui/*` to small stubs in `src/types/*.d.ts`. The real sources fail this plugin's strict check. Add each new import to its stub.
- **CSS.** `index.css` adds only Tailwind's components and utilities, with the frappe-ui preset and no preflight. The editor already applies the base styles.
- **Size.** `main.js` is about 164 KB (53 KB gzip). The CSS is about 239 KB (18 KB gzip), from scanning all of `@framework/ui`.
