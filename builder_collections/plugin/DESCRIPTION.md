# Builder Collections

Keep content, such as blog posts, team members or products, in collections. Each entry gets its own page, and any page can list entries.

## Collections

- Open **Collections** in the dashboard sidebar.
- **New Collection** starts a collection with blank fields. A field can be plain text, long text, rich text, an image, a date, a number, a switch, or a reference to entries of another collection.
- **Map a DocType**, on the arrow beside New Collection, shows the records of an existing DocType on pages. The records stay where they are, and you edit them in Desk. Only managers can map.

## Entries

- Filter, sort and choose the columns of the entry list. Edit, export or delete several entries at once.
- An empty collection can import its first entries from a spreadsheet.
- Drop an image on an image field to upload it. Rich text can hold images too.
- **Actions → Show Preview** shows the entry's page as you type, on desktop, tablet, mobile, or the full pane. **Cmd+S** saves.

## Entry pages

- Each collection has a template page, at its address followed by the entry's slug, such as `/blog/hello-world`.
- **Actions → Edit Template Page** opens that page in the editor, on the entry you are editing.
- An empty template page starts with **Entry Details**, one block for each field. To add a single field, drag it from the **Fields** group of the add panel.
- In the editor toolbar, the eye picks the entry to preview, and the pencil edits it.
- A block shows a field through the key `builder_collections.entry.<field>`.

## Lists of entries

- Add **Collection List** from the Collections group of the add panel.
- Select the list to choose its collection, its fields, a grid or a table, how many entries it shows, and filters.
- Each entry in the list links to its page.

## Drafts and publishing

- The live site shows published entries only. The editor and Preview also show drafts.
- On the live site, a block that the app adds does not show when its field is empty.
