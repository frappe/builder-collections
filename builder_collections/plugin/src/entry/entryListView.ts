import { useListView } from "@framework/ui/ListView";
import { call } from "frappe-ui";
import { ref, watch, type Ref } from "vue";
import type { Field } from "../collections";

/** The app's key in Frappe's list settings of a DocType. Desk keeps its own keys there. */
const SETTINGS_KEY = "builder_collections";

/**
 * Frappe's list view of a collection, with the columns and sort the user last chose. They are kept
 * per user in Frappe's list settings, as Desk keeps its own. Filters are not kept, so a list never
 * opens on old filters that hide entries.
 */
export const useEntryListView = (doctype: string) => {
	const view = useListView(doctype);
	view.sort.by.value = [{ fieldname: "modified", direction: "desc" }];
	let timer: ReturnType<typeof setTimeout> | undefined;
	const save = () => {
		// columns only once customized: Frappe's defaults, kept, would hide fields added later
		const columns = view.columns.isCustomized.value ? view.columns.shown.value : undefined;
		const user_settings = { [SETTINGS_KEY]: { sort: view.sort.by.value, columns } };
		clearTimeout(timer);
		timer = setTimeout(() => call("frappe.model.utils.user_settings.save", { doctype, user_settings }), 500);
	};
	call("frappe.model.utils.user_settings.get", { doctype }).then((settings: string | null) => {
		const layout = JSON.parse(settings || "{}")[SETTINGS_KEY];
		if (layout) view.restore(layout);
		watch([view.sort.by, view.columns.shown, view.columns.isCustomized], save);
	});
	return view;
};

/**
 * The titles of the entries that the shown references point to, by field and name. A reference
 * stores the entry's name, a random hash. A mapped collection has no title, so it keeps the name.
 */
export const useReferenceTitles = (references: Ref<Field[]>, rows: Ref<Record<string, any>[]>) => {
	const titles = ref<Record<string, Record<string, string>>>({});
	watch(rows, async (current) => {
		const found = await Promise.all(
			references.value.map(async (field) => {
				const names = [...new Set(current.map((row) => row[field.fieldname]).filter(Boolean))];
				const entries: { name: string; title: string }[] = names.length
					? await call("frappe.client.get_list", {
							doctype: field.links_to,
							filters: [["name", "in", names]],
							fields: ["name", "title"],
							limit_page_length: names.length,
						})
					: [];
				return [field.fieldname, Object.fromEntries(entries.map((entry) => [entry.name, entry.title]))];
			}),
		);
		titles.value = Object.fromEntries(found);
	});
	return titles;
};
