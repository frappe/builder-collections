<template>
	<CollectionsHeader :crumbs="[{ label: 'Collections', path: [] }, { label: collection.label }]" :navigate="navigate">
		<Button :icon="lucideIcon('lucide-refresh-cw')" aria-label="Reload" @click="entryList?.reload()" />
		<Dropdown :options="moreOptions" align="end">
			<template #trigger>
				<Button :icon="lucideIcon('lucide-ellipsis')" aria-label="More" />
			</template>
		</Dropdown>
		<Dropdown v-if="entryList?.selection.length" :options="entryList.actions" align="end">
			<template #trigger>
				<Button variant="solid" label="Actions" :icon-right="lucideIcon('lucide-chevrons-up-down')" />
			</template>
		</Dropdown>
		<Button
			v-else-if="isMapped(collection)"
			variant="solid"
			:icon-left="lucideIcon('lucide-external-link')"
			label="Open in Desk"
			@click="openInDesk" />
		<Button
			v-else
			variant="solid"
			:icon-left="lucideIcon('lucide-plus')"
			label="New Entry"
			@click="navigate([collection.name, 'entries', 'new'])" />
	</CollectionsHeader>

	<EntryList ref="entryList" :collection="collection" :navigate="navigate" @import="isImporting = true" />
	<ImportDialog v-model:open="isImporting" :collection="collection" :navigate="navigate" />
	<ImportHistory v-model:open="isViewingImports" :collection="collection.name" :navigate="navigate" />
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Button, Dropdown } from "frappe-ui";
import { ref } from "vue";
import CollectionsHeader from "../CollectionsHeader.vue";
import { getDeskUrl, isMapped, useTemplatePageHref, type Collection, type Navigate } from "../collections";
import ImportDialog from "../collection/ImportDialog.vue";
import ImportHistory from "../collection/ImportHistory.vue";
import { accessResource, importsResource } from "../resources";
import EntryList from "./EntryList.vue";

const props = defineProps<{ collection: Collection; navigate: Navigate }>();

const entryList = ref<InstanceType<typeof EntryList>>();

const openInDesk = () => window.open(getDeskUrl(props.collection.name), "_blank");
const templatePageHref = useTemplatePageHref()(props.collection);

const moreOptions = [
	{
		label: "Collection Settings",
		icon: lucideIcon("lucide-settings"),
		onClick: () => props.navigate([props.collection.name, "settings"]),
	},
	{
		label: "Edit Template Page",
		icon: lucideIcon("lucide-layout-template"),
		onClick: () => templatePageHref && window.location.assign(templatePageHref),
	},
	{
		label: "Import…",
		icon: lucideIcon("lucide-download"),
		condition: () => !isMapped(props.collection) && Boolean(accessResource.data?.can_import),
		onClick: () => (isImporting.value = true),
	},
	{
		label: "Import History",
		icon: lucideIcon("lucide-history"),
		condition: () => Boolean(importsResource.data?.some((row) => row.collection === props.collection.name)),
		onClick: () => (isViewingImports.value = true),
	},
];
const isImporting = ref(false);
const isViewingImports = ref(false);
</script>
