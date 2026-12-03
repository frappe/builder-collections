import { useBuilderStore } from "builder";
import { call, createListResource, createResource, getCachedResource } from "frappe-ui";
import { onUnmounted, shallowRef, watch } from "vue";
import type { Collection, Field } from "./collections";

/**
 * Every request of the app, as a frappe-ui resource with a cache key. Asking for one again returns the same
 * resource with the data it last got, and fetches again in the background. So a view shows what it
 * showed last time at once, and updates when the server answers. The cache is the editor's own
 * frappe-ui cache, so each key starts with the app's name.
 */
const key = (...parts: string[]) => ["builder_collections", ...parts];

/** The key Frappe's list view caches a DocType's meta under. */
const META_KEY = (doctype: string) => ["Meta", doctype];

const API = "builder_collections.api";
/** A collection's entries, owned or mapped. An owned collection has no DocType, so Frappe's own methods cannot reach them. */
const ENTRIES_API = "builder_collections.entries_api";

/** Calls an API method of the app, such as `callMethod("update_fields", {...})`, for a write or a one-off read. */
export const callMethod = (method: string, params?: Record<string, unknown>) => call(`${API}.${method}`, params);

/** Calls an entries method, such as `callEntriesMethod("delete_entries", {...})`. */
export const callEntriesMethod = (method: string, params?: Record<string, unknown>) =>
	call(`${ENTRIES_API}.${method}`, params);

/** The address of an entries method, for a download the browser opens. */
export const getEntriesMethodUrl = (method: string, params: Record<string, string>) =>
	`/api/method/${ENTRIES_API}.${method}?${new URLSearchParams(params)}`;

export type Resource<T> = {
	data: T | null;
	loading: boolean;
	error: Error | null;
	reload: () => Promise<T>;
	submit: (params?: Record<string, unknown>) => Promise<T>;
};

export type ListResource<T> = {
	data: T[] | null;
	loading: boolean;
	list: { loading: boolean; error: Error | null };
	update: (options: Record<string, unknown>) => void;
	reload: () => Promise<T[]>;
	next: () => void;
};

/**
 * The resource for what `source` names now, made again when it changes, or null while it names nothing.
 * A resource is made in a watcher, as making one inside a computed changes what the computed reads.
 */
export const useResourceFor = <Source, Made>(
	source: () => Source | null | undefined,
	make: (value: Source) => Made,
) => {
	const resource = shallowRef<Made | null>(null);
	watch(source, (value) => (resource.value = value ? make(value) : null), { immediate: true });
	return resource;
};

export const collectionsResource: Resource<Collection[]> = createResource({
	url: `${API}.get_collections`,
	cache: key("collections"),
	auto: true,
});

/**
 * Calls back with the names of changed records of the given DocTypes, while the calling component is
 * mounted. It works for every change: from Bob, Desk, or another tab. Frappe sends `list_update` to each
 * DocType's room on a save or a delete. A burst, such as an import, comes as one call.
 */
export const onListUpdate = (doctypes: () => string[], callback: (names: string[]) => void) => {
	const { realtime } = useBuilderStore();
	const names = new Set<string>();
	let timer: ReturnType<typeof setTimeout> | undefined;
	const listener = (update: { doctype: string; name: string }) => {
		if (!doctypes().includes(update.doctype)) return;
		names.add(update.name);
		clearTimeout(timer);
		timer = setTimeout(() => {
			callback([...names]);
			names.clear();
		}, 300);
	};
	// not the editor's doctype_subscribe: it drops a second room asked for within a second.
	// The rooms stay joined, as leaving one could stop another view on the same DocType.
	watch(doctypes, (list) => list.forEach((doctype) => realtime.emit("doctype_subscribe", doctype)), {
		immediate: true,
	});
	realtime.on("list_update", listener);
	onUnmounted(() => {
		clearTimeout(timer);
		realtime.off("list_update", listener);
	});
};

/** Keeps the collections, and the fields already loaded, fresh while the app is open. */
export const useCollectionUpdates = () =>
	onListUpdate(
		() => ["Builder Collection", "Builder Mapped Collection"],
		(names) => {
			collectionsResource.reload();
			// only fields a view loaded: a deleted collection has none to ask for. The list view's
			// meta goes with them, as an owned collection's meta comes from its fields
			names.forEach((name) => {
				getCachedResource(key("fields", name))?.reload();
				getCachedResource(META_KEY(name))?.reload();
			});
		},
	);

export const getFieldsResource = (collection: string): Resource<Field[]> =>
	createResource({
		url: `${API}.get_fields`,
		params: { collection },
		cache: key("fields", collection),
		auto: true,
	});

/**
 * Gives Frappe's list view an owned collection's fields. The list view reads a DocType's meta through
 * a resource cached under `["Meta", doctype]`, and a resource asked for again by its key is the same
 * one. So this resource, made first, is the one the list view reads. Call it before `useListView`.
 */
export const seedEntryMeta = (collection: string) =>
	createResource({
		url: `${ENTRIES_API}.get_entry_meta`,
		params: { collection },
		cache: META_KEY(collection),
		auto: true,
	});

/** The entries list. It takes the same options as a list resource of a DocType. */
export const getEntriesResource = (collection: string): ListResource<Record<string, any>> =>
	createListResource({ doctype: collection, url: `${ENTRIES_API}.get_entries`, cache: key("entries", collection) });

export const getCountResource = (collection: string): Resource<number> =>
	createResource({ url: `${ENTRIES_API}.get_entry_count`, cache: key("count", collection) });

export const getEntryResource = (collection: string, name: string): Resource<Record<string, any>> =>
	createResource({
		url: `${ENTRIES_API}.get_entry`,
		params: { collection, name },
		cache: key("entry", collection, name),
		auto: true,
	});

/** The entries a reference field can pick. An owned collection lists titles, a mapped one names. */
export const getReferencesResource = (collection: string): Resource<{ name: string; title?: string }[]> =>
	createResource({
		url: `${ENTRIES_API}.get_reference_entries`,
		params: { collection },
		cache: key("references", collection),
		auto: true,
	});

/** A Collection List's entries, drafts included, as the canvas shows them. */
export const getListEntriesResource = ({
	collection,
	limit,
	filters,
}: {
	collection: string;
	limit: number;
	filters: unknown[];
}): Resource<Record<string, any>[]> =>
	createResource({
		url: `${API}.get_list_entries`,
		params: { collection, limit, filters },
		cache: key("list", collection, String(limit), JSON.stringify(filters)),
	});

/** What this user may do in the app. Only a manager maps an existing DocType, where the site allows it. */
type Access = {
	is_manager: boolean;
	can_map: boolean;
	can_create: boolean;
	can_import: boolean;
	can_chat: boolean;
};

export const accessResource: Resource<Access> = createResource({
	url: `${API}.get_access`,
	cache: key("access"),
	auto: true,
});

export const getMappableDoctypesResource = (): Resource<string[]> =>
	createResource({
		url: `${API}.get_mappable_doctypes`,
		cache: key("mappable-doctypes"),
		auto: true,
	});

export type DoctypeField = { fieldname: string; label: string; fieldtype: string; unique: 0 | 1 };

export const getDoctypeFieldsResource = (doctype: string): Resource<DoctypeField[]> =>
	createResource({
		url: `${API}.get_doctype_fields`,
		params: { doctype },
		cache: key("doctype-fields", doctype),
		auto: true,
	});

export type CollectionImport = {
	name: string;
	collection: string;
	status: "Queued" | "Running" | "Done" | "Failed";
	imported: number;
	updated: number;
	skipped: number;
	/** the records the preview counted, 0 when a site is read page by page */
	total: number;
	failed: number;
	/** the source config as JSON, such as `{"type": "feed", "url": ...}` */
	source: string;
	log: string | null;
	creation: string;
};

export const IMPORT_DOCTYPE = "Builder Collection Import";

/** The latest imports, through Frappe's own list method. Only a user who may import can read them. */
export const importsResource: ListResource<CollectionImport> = createListResource({
	doctype: IMPORT_DOCTYPE,
	fields: ["name", "collection", "status", "imported", "updated", "skipped", "failed", "total", "source", "log", "creation"],
	orderBy: "creation desc",
	pageLength: 20,
	cache: key("imports"),
});
