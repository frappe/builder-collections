<template>
	<div class="flex h-full min-h-0">
		<div class="flex min-w-0 flex-1 flex-col">
			<p v-if="error" class="p-6 text-p-sm text-ink-red-6">{{ error }}</p>
			<div v-else-if="!isLoaded" class="flex flex-1 items-center justify-center">
				<LoadingIndicator class="size-5 text-ink-gray-5" />
			</div>
			<CollectionEditor v-else-if="path[0] === 'new'" :navigate="navigate" />
			<MapDoctypeForm v-else-if="path[0] === 'map'" :navigate="navigate" />
			<CollectionList v-else-if="!collection" :navigate="navigate" />
			<CollectionEditor
				v-else-if="path[1] === 'settings'"
				:key="collection.name"
				:collection="collection"
				:navigate="navigate" />
			<EntryForm
				v-else-if="path[1] === 'entries' && path[2]"
				:key="`${collection.name}/${path[2]}`"
				:collection="collection"
				:entry="path[2]"
				:navigate="navigate" />
			<CollectionPage v-else :collection="collection" :navigate="navigate" />
		</div>
		<BobPanel v-if="canChat && isBobOpen" :screen-context="screenContext" />
	</div>
</template>

<script setup lang="ts">
import { LoadingIndicator } from "frappe-ui";
import { computed, onMounted } from "vue";
import { canChat, isBobOpen } from "./bob";
import BobPanel from "./BobPanel.vue";
import CollectionEditor from "./collection/CollectionEditor.vue";
import CollectionList from "./collection/CollectionList.vue";
import CollectionPage from "./entry/CollectionPage.vue";
import { collections, type Navigate } from "./collections";
import EntryForm from "./entry/EntryForm.vue";
import MapDoctypeForm from "./collection/MapDoctypeForm.vue";
import { getErrorMessage } from "./errors";
import { collectionsResource, useCollectionUpdates } from "./resources";

/** The path is ["new"], ["map"], [collection], [collection, "settings"], or [collection, "entries", entry or "new"]. */
const props = defineProps<{ path: string[]; navigate: Navigate }>();

/** The cached collections show at once. A spinner only shows before the first answer ever arrives. */
const isLoaded = computed(() => collectionsResource.data != null);
const error = computed(() =>
	!isLoaded.value && collectionsResource.error ? getErrorMessage(collectionsResource.error) : "",
);
const collection = computed(() => collections.value.find((row) => row.name === props.path[0]));

/** What Bob's panel sends with each message: the open collection, and its open entry. */
function screenContext() {
	const [, view, entry] = props.path;
	return {
		collection: collection.value?.name,
		entry: view === "entries" && entry !== "new" ? entry : undefined,
	};
}

onMounted(() => collectionsResource.reload());
useCollectionUpdates();
</script>
