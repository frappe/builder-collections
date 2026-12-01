<template>
	<CollectionsHeader :crumbs="[{ label: 'Collections' }]" :navigate="navigate">
		<Dropdown v-if="canImport" :options="moreOptions" align="end">
			<template #trigger>
				<Button :icon="lucideIcon('lucide-ellipsis')" aria-label="More" />
			</template>
		</Dropdown>
		<!-- Desk's Add button: the main action, and on its chevron the other ways to add one -->
		<div class="flex gap-px">
			<Button
				variant="solid"
				:class="{ 'rounded-r-none': canMap }"
				:icon-left="lucideIcon('lucide-plus')"
				label="New Collection"
				@click="navigate(['new'])" />
			<Dropdown v-if="canMap" :options="createOptions" align="end">
				<template #trigger>
					<Button
						variant="solid"
						class="rounded-l-none"
						:icon="lucideIcon('lucide-chevron-down')"
						aria-label="More ways to add a collection" />
				</template>
			</Dropdown>
		</div>
	</CollectionsHeader>
	<ImportDialog v-model:open="isImporting" :navigate="navigate" />
	<ImportHistory v-model:open="isViewingImports" :navigate="navigate" />

	<div class="flex min-h-0 flex-1 flex-col">
		<div class="flex shrink-0 items-center gap-2 px-5 py-2.5">
			<div class="flex flex-wrap items-center gap-2">
				<QuickFilter
					v-for="filter in quickFilters"
					:key="filter.fieldname"
					v-model="filter.value"
					v-model:matchesPart="filter.matchesPart"
					:label="filter.label" />
				<div class="w-40">
					<FormControl v-model="source" type="select" :options="SOURCE_OPTIONS" />
				</div>
			</div>
			<div class="ml-auto flex shrink-0 items-center gap-2">
				<FilterButton v-model="conditions" :fields="FILTER_FIELDS" />
				<SortButton v-model:field="sortField" v-model:order="sortOrder" :options="SORT_FIELDS" />
			</div>
		</div>

		<RecordList
			class="px-5"
			:columns="COLUMNS"
			:rows="rows"
			:getHref="(row) => `/builder/dashboard/collections/${row.name}`"
			@open="(row) => navigate([row.name])">
			<template #cell="{ row, column, value }">
				<div v-if="column.key === 'label'" class="flex min-w-0 items-center gap-2">
					<component :is="lucideIcon('lucide-database')" class="size-4 shrink-0 text-ink-gray-5" />
					<span class="truncate text-base-medium text-ink-gray-9">{{ value }}</span>
				</div>
				<Badge
					v-else-if="column.key === 'doctype'"
					size="sm"
					:theme="isMapped(row) ? 'blue' : 'gray'"
					:label="isMapped(row) ? row.name : 'Owned'" />
				<div v-else class="truncate text-base text-ink-gray-8">{{ value }}/:slug</div>
			</template>
			<template #empty>
				<EmptyState
					v-if="isFiltered"
					icon="lucide-database"
					title="No collections found"
					description="Clear the filters to see all." />
				<EmptyState
					v-else
					icon="lucide-database"
					title="No collections yet"
					description="Create one to start.">
					<Button
						:icon-left="lucideIcon('lucide-plus')"
						label="Create"
						@click="navigate(['new'])" />
					<Button
						v-if="canImport"
						:icon-left="lucideIcon('lucide-import')"
						label="Import"
						@click="isImporting = true" />
				</EmptyState>
			</template>
		</RecordList>

		<div class="flex h-[45px] shrink-0 items-center justify-end border-t border-outline-gray-1 px-5">
			<span class="text-sm text-ink-gray-5">{{ rows.length }} of {{ collections.length }}</span>
		</div>
	</div>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Badge, Button, Dropdown, FormControl } from "frappe-ui";
import { computed, ref } from "vue";
import CollectionsHeader from "../CollectionsHeader.vue";
import { collections, isMapped, type Collection, type Navigate } from "../collections";
import EmptyState from "../list/EmptyState.vue";
import ImportDialog from "./ImportDialog.vue";
import ImportHistory from "./ImportHistory.vue";
import FilterButton from "../list/FilterButton.vue";
import { isComplete, matchesCondition, type Condition } from "../list/filters";
import QuickFilter from "../list/QuickFilter.vue";
import RecordList from "../list/RecordList.vue";
import { accessResource, importsResource } from "../resources";
import SortButton from "../list/SortButton.vue";

const props = defineProps<{ navigate: Navigate }>();

// only a manager maps an existing DocType, and a site can turn mapping off. Importing follows the import DocType's permissions
const canMap = computed(() => Boolean(accessResource.data?.can_map));
const canImport = computed(() => Boolean(accessResource.data?.can_import));
const isImporting = ref(false);
const isViewingImports = ref(false);
const createOptions = [
	{
		group: "Create",
		hideLabel: true,
		options: [
			{
				label: "New collection",
				icon: lucideIcon("lucide-plus"),
				description: "Start empty",
				onClick: () => props.navigate(["new"]),
			},
		],
	},
	{
		group: "Map",
		hideLabel: true,
		options: [
			{
				label: "Map a DocType",
				icon: lucideIcon("lucide-link"),
				description: "Show a DocType's records",
				onClick: () => props.navigate(["map"]),
			},
		],
	},
];
const moreOptions = [
	{ label: "Import…", icon: lucideIcon("lucide-download"), onClick: () => (isImporting.value = true) },
	{
		label: "Import History",
		icon: lucideIcon("lucide-history"),
		condition: () => Boolean(importsResource.data?.length),
		onClick: () => (isViewingImports.value = true),
	},
];

/** Source is where the entries live: a DocType the app made, or one a mapped collection reads. */
const COLUMNS = [
	{ key: "label", label: "Collection", width: "minmax(0,1.5fr)" },
	{ key: "url", label: "Address" },
	{ key: "doctype", label: "Source" },
];
const SOURCE_OPTIONS = [
	{ label: "Any source", value: "" },
	{ label: "Owned", value: "Builder Collection" },
	{ label: "Mapped", value: "Builder Mapped Collection" },
];
const FILTER_FIELDS = [
	{ fieldname: "label", label: "Collection" },
	{ fieldname: "url", label: "Address" },
	{ fieldname: "name", label: "DocType" },
];
const SORT_FIELDS = [
	{ value: "label", label: "Collection" },
	{ value: "url", label: "Address" },
];

const quickFilters = ref([
	{ fieldname: "label", label: "Collection", value: "", matchesPart: true },
	{ fieldname: "url", label: "Address", value: "", matchesPart: true },
]);
const source = ref("");
const conditions = ref<Condition[]>([]);
const sortField = ref("label");
const sortOrder = ref<"asc" | "desc">("asc");

const isFiltered = computed(() =>
	Boolean(source.value || conditions.value.length || quickFilters.value.some((filter) => filter.value)),
);

/** The registry gives every collection at once, so the list filters and sorts them here. */
const rows = computed(() => {
	const quick: Condition[] = quickFilters.value
		.filter((filter) => filter.value)
		.map((filter) => [filter.fieldname, filter.matchesPart ? "like" : "=", filter.value]);
	const all = [...quick, ...conditions.value.filter(isComplete)];
	const direction = sortOrder.value === "asc" ? 1 : -1;
	return collections.value
		.filter((row) => !source.value || row.doctype === source.value)
		.filter((row) => all.every((condition) => matchesCondition(row, condition)))
		.sort(
			(a: Collection, b: Collection) =>
				direction *
				String(a[sortField.value as keyof Collection]).localeCompare(
					String(b[sortField.value as keyof Collection]),
				),
		);
});
</script>
