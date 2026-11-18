<template>
	<!-- each row is Builder's own property control, so labels and controls line up with Builder's sections -->
	<div class="flex flex-col gap-3">
		<BasePropertyControl
			propertyKey="builder_cms_collection"
			label="Collection"
			placeholder="Pick a collection"
			:component="Combobox"
			:options="collectionOptions"
			:getModelValue="() => options.collection"
			:setModelValue="pickCollection" />
		<BasePropertyControl
			propertyKey="builder_cms_fields"
			label="Fields"
			placeholder="Pick fields"
			:component="MultiSelect"
			:options="fieldOptions"
			:getModelValue="() => options.fields"
			:setModelValue="pickFields" />
		<BasePropertyControl
			propertyKey="builder_cms_layout"
			label="Layout"
			:component="OptionToggle"
			:options="LAYOUTS"
			:getModelValue="() => options.layout"
			:setModelValue="pickLayout" />
		<BasePropertyControl
			propertyKey="builder_cms_limit"
			label="Items"
			:enableSlider="true"
			:minValue="1"
			:maxValue="200"
			:getModelValue="() => options.limit"
			:setModelValue="(value: string | number) => setLimit(Number(value))" />
		<BasePropertyControl
			propertyKey="builder_cms_filters"
			label="Filters"
			:component="FilterButton"
			:fields="fields"
			:getModelValue="() => conditions"
			:setModelValue="(rows: Condition[]) => (conditions = rows)" />
	</div>
</template>

<script setup lang="ts">
import { BasePropertyControl, OptionToggle, type Block } from "builder";
import { Combobox, MultiSelect } from "frappe-ui";
import { computed, ref, shallowRef, watch } from "vue";
import { collections, type Field } from "../collections";
import { showError } from "../errors";
import FilterButton from "../FilterButton.vue";
import { isComplete, type Condition } from "../filters";
import { getFieldsResource, getListEntriesResource, type Resource } from "../resources";
import { getDefaultFields, getEntryListBlock, isShown } from "./entryBlocks";
import {
	getListOptions,
	makeEntryList,
	replaceEntryList,
	setListEntries,
	setListFields,
	type ListOptions,
} from "./entryLists";

/** The right panel's options for a Collection List. `list` is its repeater, which keeps them. */
const props = defineProps<{ list: Block }>();

const LAYOUTS = [
	{ label: "Grid", value: "grid" },
	{ label: "Table", value: "table" },
];

const options = computed(() => getListOptions(props.list));
const collectionOptions = computed(() =>
	collections.value.map((row) => ({ label: row.label, value: row.name })),
);
// a resource is made in a watcher, as making one inside a computed changes what the computed reads
const fieldsResource = shallowRef<Resource<Field[]> | null>(null);
watch(
	() => options.value.collection,
	(collection) => (fieldsResource.value = getFieldsResource(collection)),
	{ immediate: true },
);
const fields = computed(() => fieldsResource.value?.data ?? []);
const fieldOptions = computed(() =>
	fields.value.filter(isShown).map((field) => ({ label: field.label, value: field.fieldname })),
);

const loadFields = (collection: string) => {
	const resource = getFieldsResource(collection);
	return resource.data ?? resource.reload();
};
const loadEntries = (next: ListOptions) => {
	const resource = getListEntriesResource(next);
	return resource.data ?? resource.reload();
};
const run = (change: () => Promise<void>) => change().catch(showError);

const pickCollection = (name: string | null) =>
	run(async () => {
		const collection = collections.value.find((row) => row.name === name);
		if (!collection || collection.name === options.value.collection) return;
		// the old filters and fields name the old collection's fields
		const next = { ...options.value, collection: collection.name, filters: [] };
		const [nextFields, entries] = await Promise.all([loadFields(collection.name), loadEntries(next)]);
		const block = makeEntryList(
			collection,
			nextFields,
			{ ...next, fields: getDefaultFields(nextFields) },
			entries,
		);
		replaceEntryList(props.list, block);
	});

const getCollection = () => collections.value.find((row) => row.name === options.value.collection);

/** A new layout needs other blocks. The entries stay the same, so the key does too. */
const pickLayout = (layout: ListOptions["layout"]) =>
	run(async () => {
		const collection = getCollection();
		if (!collection || layout === options.value.layout) return;
		const next = { ...options.value, layout };
		const allFields = await loadFields(collection.name);
		replaceEntryList(props.list, getEntryListBlock(collection, allFields, props.list.dataKey.key, next));
	});

const pickFields = (names: string[]) => {
	const collection = getCollection();
	if (!collection || names.length === 0) return;
	const picked = fields.value.filter((field) => names.includes(field.fieldname));
	const next = { ...options.value, fields: picked.map((field) => field.fieldname) };
	setListFields(
		props.list,
		getEntryListBlock(collection, fields.value, props.list.dataKey.key, next),
		next,
	);
};

const setEntries = (changes: Partial<ListOptions>) =>
	run(async () => {
		const next = { ...options.value, ...changes };
		setListEntries(props.list, next, await loadEntries(next));
	});

const setLimit = (limit: number) => {
	if (Number.isInteger(limit) && limit > 0 && limit !== options.value.limit) setEntries({ limit });
};

// a row still being filled in stays here, and the list gets the finished rows only
const conditions = ref<Condition[]>([...options.value.filters]);
const isSame = (rows: Condition[]) =>
	JSON.stringify(rows.filter(isComplete)) === JSON.stringify(options.value.filters);
watch(
	() => options.value.filters,
	(filters) => !isSame(conditions.value) && (conditions.value = [...filters]),
);
watch(conditions, (rows) => !isSame(rows) && setEntries({ filters: rows.filter(isComplete) }));
</script>
