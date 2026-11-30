import { usePageStore } from "builder";
import { computed, watch, type ComputedRef } from "vue";
import type { Collection } from "../collections";
import { getListEntriesResource, useResourceFor } from "../resources";

const LIMIT = 200;

/** The entry a template page shows in the editor. It fills `:slug`, as Builder's URL Variables do. */
export const usePageEntry = (collection: ComputedRef<Collection | undefined>) => {
	const pageStore = usePageStore();
	const entriesResource = useResourceFor(
		() => collection.value?.name,
		(name) => {
			const resource = getListEntriesResource({ collection: name, limit: LIMIT, filters: [] });
			resource.reload();
			return resource;
		},
	);
	const entries = computed(() => entriesResource.value?.data ?? []);
	const slug = computed<string | null>(() => pageStore.routeVariables.slug || null);
	const entry = computed(() => entries.value.find((row) => row.slug === slug.value));
	const setSlug = (value: string) => pageStore.setRouteVariable("slug", value);

	// a page with no entry picked, or whose entry is gone, shows the newest. A slug older than the
	// newest LIMIT entries is not in the list, so it is only replaced when the list holds every entry
	watch(
		entries,
		(rows) => {
			const isGone = rows.length < LIMIT && !rows.some((row) => row.slug === slug.value);
			if (rows.length > 0 && (!slug.value || isGone)) setSlug(rows[0].slug);
		},
		{ immediate: true },
	);

	/** After a save: the page and the list show the saved values. A new slug moves the page with it. */
	const showSaved = (saved: Record<string, any>) => {
		entriesResource.value?.reload();
		if (saved.slug !== slug.value) setSlug(saved.slug);
		else pageStore.setPageData(pageStore.activePage);
	};

	return { entries, slug, entry, setSlug, showSaved };
};

export type PageEntry = ReturnType<typeof usePageEntry>;
