<!-- Frappe's own list view, from @framework/ui. A mapped collection gives it its DocType, an owned one its fields. -->
<template>
	<div class="flex min-h-0 flex-1 flex-col">
		<div class="flex shrink-0 items-center gap-2 px-5 py-2.5">
			<div v-if="!mapped" class="w-40 shrink-0">
				<FormControl
					v-model="status"
					type="select"
					:options="STATUS_OPTIONS"
					aria-label="Status"
				/>
			</div>
			<!-- the strip fits as many inputs as its width allows, so it takes the free width -->
			<div class="min-w-0 flex-1">
				<QuickFilter
					v-model:filters="view.filters.conditions.value"
					v-model:fields="quickFilterFields"
					v-model:customizing="view.quickFilter.customizing.value"
					:doctype="collection.name"
				/>
			</div>
			<div
				v-if="!view.quickFilter.customizing.value"
				class="ml-auto flex shrink-0 items-center gap-2"
			>
				<Filter v-model="view.filters.conditions.value" :doctype="collection.name" />
				<SortBy v-model="view.sort.by.value" :doctype="collection.name" />
				<ColumnSettings
					v-model="view.columns.shown.value"
					:doctype="collection.name"
					:canReset="view.columns.isCustomized.value"
					@reset="view.columns.reset()"
				/>
			</div>
		</div>

		<BulkEdit
			v-if="isEditing && selection.length"
			:collection="collection"
			:fields="fieldsResource.data ?? []"
			:names="selection"
			@close="isEditing = false"
			@updated="onUpdated"
		/>

		<List
			v-model:selection="selection"
			v-model:sort="view.sort.by.value"
			:columns="view.columns.shown.value"
			:rows="entries"
			:rowLink="mapped ? undefined : getRoute"
			gutter="1.25rem"
			@column-resize="resizeColumn"
			@column-reset="resetColumn"
		>
			<template #cell="{ row, column, value }">
				<Badge
					v-if="column.fieldname === 'published'"
					size="sm"
					:theme="value === '1' ? 'green' : 'gray'"
					:label="value === '1' ? 'Published' : 'Draft'"
				/>
				<img
					v-else-if="imageFields.has(column.fieldname) && value"
					:src="value"
					:alt="column.label"
					loading="lazy"
					class="size-7 rounded-4 bg-surface-gray-2 object-cover"
				/>
				<!-- a mapped record is edited in Desk, which is outside the editor's routes -->
				<a
					v-else-if="
						mapped && column.fieldname === view.columns.shown.value[0]?.fieldname
					"
					:href="getDeskUrl(collection.name, row.name)"
					target="_blank"
					class="truncate text-base text-ink-gray-8 hover:underline"
				>
					{{ value }}
				</a>
				<div v-else class="truncate text-base text-ink-gray-8">
					{{ titles[column.fieldname]?.[value] ?? value }}
				</div>
			</template>
			<!-- a spinner, not the List's skeleton rows, while the first rows load -->
			<template #empty>
				<div v-if="entriesResource.data == null" class="flex justify-center py-16">
					<LoadingIndicator class="size-5 text-ink-gray-5" />
				</div>
				<EmptyState
					v-else
					class="py-16"
					icon="lucide-file"
					:title="
						isFiltered
							? `No ${collection.label} found`
							: `No ${collection.label} created`
					"
					:description="
						isFiltered
							? 'Clear the filters to see all records.'
							: `Create your first ${collection.label} to get started.`
					"
				>
					<template v-if="!mapped && !isFiltered">
						<Button
							:icon-left="lucideIcon('lucide-plus')"
							label="Create"
							@click="navigate([collection.name, 'entries', 'new'])"
						/>
						<Button
							:icon-left="lucideIcon('lucide-import')"
							label="Import"
							@click="openImport"
						/>
					</template>
				</EmptyState>
			</template>
		</List>

		<ListFooter
			v-model:pageSize="pageLength"
			class="px-5"
			:rowCount="entries.length"
			:totalCount="countResource.data ?? 0"
			:hasCounts="countResource.data != null"
			@load-more="entriesResource.next()"
		/>
	</div>
</template>

<script setup lang="ts">
import { ColumnSettings, fetchFields } from "@framework/ui/ColumnSettings";
import { List, ListFooter } from "@framework/ui/experimental/List";
import { Filter } from "@framework/ui/Filter";
import { QuickFilter } from "@framework/ui/QuickFilter";
import { SortBy } from "@framework/ui/SortBy";
import { lucideIcon } from "builder";
import { confirm } from "builder/internal/utils/helpers";
import { Badge, Button, call, FormControl, LoadingIndicator, toast } from "frappe-ui";
import { computed, ref, watch } from "vue";
import BulkEdit from "./BulkEdit.vue";
import {
	collections,
	getDeskUrl,
	getEntryDoctype,
	isMapped,
	type Collection,
	type Navigate,
} from "../collections";
import EmptyState from "../list/EmptyState.vue";
import { useEntryListView, useReferenceTitles } from "./entryListView";
import { showError } from "../errors";
import {
	callEntriesMethod,
	getCountResource,
	getEntriesMethodUrl,
	getEntriesResource,
	getFieldsResource,
	onListUpdate,
} from "../resources";

const props = defineProps<{ collection: Collection; navigate: Navigate }>();

const STATUS_OPTIONS = [
	{ label: "Any status", value: "" },
	{ label: "Published", value: "Yes" },
	{ label: "Draft", value: "No" },
];
const PUBLISHED_FIELD = {
	label: "Published",
	value: "published",
	fieldname: "published",
	fieldtype: "Check",
};

const view = useEntryListView(props.collection);

const mapped = computed(() => isMapped(props.collection));
// cached resources: a revisit shows the last rows at once, and the reload below updates them
const fieldsResource = getFieldsResource(props.collection.name);
const entriesResource = getEntriesResource(props.collection.name);
const countResource = getCountResource(props.collection.name);
const entries = computed(() => entriesResource.data ?? []);
const imageFields = computed(
	() =>
		new Set(
			(fieldsResource.data ?? [])
				.filter((field) => field.fieldtype === "Attach Image")
				.map((field) => field.fieldname)
		)
);
const isOwned = (name?: string) =>
	collections.value.some((row) => row.name === name && !isMapped(row));
const titles = useReferenceTitles(
	computed(() => (fieldsResource.data ?? []).filter((field) => isOwned(field.links_to))),
	entries
);
const selection = ref<string[]>([]);
const isEditing = ref(false);
const pageLength = ref(20);
const isFiltered = computed(() => view.filters.conditions.value.length > 0);
const fields = computed(() => fetchFields(view.columns.wire.value));
/** Frappe's quick filter shows a Check as a box, which cannot ask for drafts. This select edits the same filter list. */
const status = computed({
	get: () =>
		String(
			view.filters.conditions.value.find((condition) => condition.fieldname === "published")
				?.value ?? ""
		),
	set: (value: string) => {
		const others = view.filters.conditions.value.filter(
			(condition) => condition.fieldname !== "published"
		);
		view.filters.conditions.value = value
			? [
					...others,
					{ fieldname: "published", operator: "equals", value, field: PUBLISHED_FIELD },
			  ]
			: others;
	},
});
/** Frappe puts "Name" first. An owned entry's name is a random hash, so its list leaves that one out. */
const quickFilterFields = computed({
	get: () =>
		mapped.value
			? view.quickFilter.fields.value
			: view.quickFilter.fields.value.filter((field) => field.fieldname !== "name"),
	set: (fields) => (view.quickFilter.fields.value = fields),
});

const load = async () => {
	// the columns come from the DocType. Before it loads, a fetch would only ask for the name
	if (!view.columns.wire.value.length) return;
	const filters = view.filters.wire.value;
	entriesResource.update({
		fields: fields.value,
		filters,
		orderBy: view.sort.orderBy.value || "modified desc",
		pageLength: pageLength.value,
		start: 0,
	});
	selection.value = [];
	await Promise.all([
		entriesResource.reload(),
		countResource.submit({ doctype: props.collection.name, filters }),
	]).catch(showError);
};

const resizeColumn = ({ fieldname, width }: { fieldname: string; width: string }) =>
	view.columns.setWidth(fieldname, width);
const resetColumn = ({ fieldname }: { fieldname: string }) => view.columns.resetWidth(fieldname);

const getRoute = (row: Record<string, unknown>) =>
	`/dashboard/collections/${props.collection.name}/entries/${row.name}`;

const onUpdated = () => {
	isEditing.value = false;
	load();
};

/** Desk's export, as a CSV of the selected entries with the shown columns. */
const exportSelected = () => {
	if (!mapped.value) {
		const params = { collection: props.collection.name, fields: JSON.stringify(fields.value) };
		const names = JSON.stringify(selection.value);
		return window.open(getEntriesMethodUrl("export_entries", { ...params, names }), "_blank");
	}
	const params = new URLSearchParams({
		doctype: props.collection.name,
		file_format_type: "CSV",
		title: props.collection.label,
		fields: JSON.stringify(fields.value),
		selected_items: JSON.stringify(selection.value),
	});
	window.open(`/api/method/frappe.desk.reportview.export_query?${params}`, "_blank");
};

const deleteSelected = async () => {
	const count = selection.value.length;
	if (
		!(await confirm(
			`Delete ${count} ${count === 1 ? "entry" : "entries"}? This cannot be undone.`
		))
	)
		return;
	try {
		if (mapped.value) {
			// Frappe deletes up to 10 records at once and queues more
			await call("frappe.desk.reportview.delete_items", {
				doctype: props.collection.name,
				items: selection.value,
			});
			if (count > 10) toast.success("The entries are deleted in the background");
		} else {
			await callEntriesMethod("delete_entries", {
				collection: props.collection.name,
				names: selection.value,
			});
		}
		await load();
	} catch (error) {
		showError(error);
	}
};

/** Desk's Actions menu, for the selected entries. The page header shows it in place of its main button. */
const actions = [
	{ label: "Edit", icon: lucideIcon("lucide-pencil"), onClick: () => (isEditing.value = true) },
	{ label: "Export", icon: lucideIcon("lucide-download"), onClick: exportSelected },
	{ label: "Delete", icon: lucideIcon("lucide-trash-2"), theme: "red", onClick: deleteSelected },
];

/** Adds an entry for each row of a CSV whose first row names the fields, as an export writes it. */
const importFile = async (file: File) => {
	try {
		const result: { imported: number; failed: { row: number; message: string }[] } =
			await callEntriesMethod("import_entries", {
				collection: props.collection.name,
				content: await file.text(),
			});
		toast.success(
			`Imported ${result.imported} ${result.imported === 1 ? "entry" : "entries"}`
		);
		result.failed
			.slice(0, 3)
			.forEach((failure) => toast.error(`Row ${failure.row}: ${failure.message}`));
		await load();
	} catch (error) {
		showError(error);
	}
};

const openImport = () => {
	const input = document.createElement("input");
	input.type = "file";
	input.accept = ".csv,text/csv";
	input.onchange = () => input.files?.[0] && importFile(input.files[0]);
	input.click();
};

onListUpdate(() => [getEntryDoctype(props.collection)], load);
watch([() => view.filters.wire.value, () => view.sort.orderBy.value, fields, pageLength], load, {
	immediate: true,
});

defineExpose({ reload: load, selection, actions });
</script>
