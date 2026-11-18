import { createListResource, createResource } from "frappe-ui";
import type { Collection, Field } from "./collections";

/**
 * Every CMS request, as a frappe-ui resource with a cache key. Asking for one again returns the same
 * resource with the data it last got, and fetches again in the background. So a view shows what it
 * showed last time at once, and updates when the server answers. The cache is the editor's own
 * frappe-ui cache, so each key starts with the app's name.
 */
const key = (...parts: string[]) => ["builder_cms", ...parts];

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

export const collectionsResource: Resource<Collection[]> = createResource({
	url: "builder_cms.api.get_collections",
	cache: key("collections"),
	auto: true,
});

export const getFieldsResource = (collection: string): Resource<Field[]> =>
	createResource({
		url: "builder_cms.api.get_fields",
		params: { collection },
		cache: key("fields", collection),
		auto: true,
	});

export const getEntriesResource = (collection: string): ListResource<Record<string, any>> =>
	createListResource({ doctype: collection, cache: key("entries", collection) });

export const getCountResource = (collection: string): Resource<number> =>
	createResource({ url: "frappe.client.get_count", cache: key("count", collection) });

export const getEntryResource = (collection: string, name: string): Resource<Record<string, any>> =>
	createResource({
		url: "frappe.client.get",
		params: { doctype: collection, name },
		cache: key("entry", collection, name),
		auto: true,
	});

/** The entries a reference field can pick. An owned collection lists titles, a mapped one names. */
export const getReferencesResource = (
	collection: string,
	hasTitle: boolean,
): Resource<{ name: string; title?: string }[]> =>
	createResource({
		url: "frappe.client.get_list",
		params: {
			doctype: collection,
			fields: hasTitle ? ["name", "title"] : ["name"],
			order_by: "modified desc",
			limit_page_length: 500,
		},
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
}): Resource<Record<string, unknown>[]> =>
	createResource({
		url: "builder_cms.api.get_list_entries",
		params: { collection, limit, filters },
		cache: key("list", collection, String(limit), JSON.stringify(filters)),
	});

/** What this user may do in the CMS. Only a manager maps an existing DocType. */
export const accessResource: Resource<{ is_manager: boolean; can_create: boolean }> = createResource({
	url: "builder_cms.api.get_access",
	cache: key("access"),
	auto: true,
});

export const getMappableDoctypesResource = (): Resource<string[]> =>
	createResource({
		url: "builder_cms.api.get_mappable_doctypes",
		cache: key("mappable-doctypes"),
		auto: true,
	});

export type DoctypeField = { fieldname: string; label: string; fieldtype: string; unique: 0 | 1 };

export const getDoctypeFieldsResource = (doctype: string): Resource<DoctypeField[]> =>
	createResource({
		url: "builder_cms.api.get_doctype_fields",
		params: { doctype },
		cache: key("doctype-fields", doctype),
		auto: true,
	});
