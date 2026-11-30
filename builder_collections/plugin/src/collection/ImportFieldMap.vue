<template>
	<!-- the viewport has its own height limit: a percentage height cannot resolve against the dialog's,
	     so a limit on the step above would never make it scroll -->
	<div class="overflow-hidden rounded-6 border border-outline-gray-2">
		<ScrollArea viewportClass="max-h-[45vh] overscroll-y-none">
			<div
				class="sticky top-0 z-10 grid grid-cols-[minmax(0,1fr)_1rem_minmax(0,1.4fr)] gap-3 border-b border-outline-gray-2 bg-surface-gray-1 px-3 py-1.5 text-p-xs font-medium text-ink-gray-5">
				<span class="truncate">{{ collectionLabel }} field</span>
				<span />
				<span>Source column</span>
			</div>
			<div class="divide-y divide-outline-gray-1">
				<ImportFieldRow
					v-for="field in orderedFields"
					:key="field.fieldname"
					v-bind="getRow(field)"
					v-on="getHandlers(field)" />
			</div>
		</ScrollArea>
	</div>
</template>

<script setup lang="ts">
import { ScrollArea } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { collections, type Field } from "../collections";
import ImportFieldRow, { type Policy } from "./ImportFieldRow.vue";
import type { ImportCheck, ImportColumn, ImportRecord } from "./importTypes";

/** Each field of the collection and the column that fills it. Fields that need the user come first, then
 * the mapped ones, then the fields no column fills. The order is set once, so a row does not jump as
 * the user picks. */
const props = defineProps<{
	fields: Field[];
	columns: ImportColumn[];
	records: ImportRecord[];
	/** how many records the preview read */
	read: number;
	/** how many of them have a value in each column */
	filled: Record<string, number>;
	check: ImportCheck | null;
	collectionLabel: string;
}>();
/** column to fieldname, as the server takes it */
const fieldMap = defineModel<Record<string, string>>("fieldMap", { required: true });
const defaults = defineModel<Record<string, unknown>>("defaults", { required: true });
const createMissing = defineModel<string[]>("createMissing", { required: true });

const getColumn = (fieldname: string) =>
	Object.keys(fieldMap.value).find((column) => fieldMap.value[column] === fieldname) ?? "";

const needsUser = (field: Field) =>
	Boolean(props.check?.problems.some((problem) => problem.field === field.fieldname)) ||
	Boolean(props.check?.unmatched[field.fieldname]);

/** fieldnames in the order the rows show, set once per collection */
const order = ref<string[] | null>(null);
watch(
	() => [props.fields, props.check] as const,
	([fields, check], previous) => {
		if (fields !== previous?.[0]) order.value = null;
		if (order.value || !fields.length || !check) return;
		const isMapped = (field: Field) => Boolean(getColumn(field.fieldname));
		order.value = [
			...fields.filter(needsUser),
			...fields.filter((field) => !needsUser(field) && isMapped(field)),
			...fields.filter((field) => !needsUser(field) && !isMapped(field)),
		].map((field) => field.fieldname);
	},
	{ immediate: true },
);

const orderedFields = computed(
	() =>
		(order.value ?? [])
			.map((name) => props.fields.find((field) => field.fieldname === name))
			.filter(Boolean) as Field[],
);

/** The column's value in the first record that has one, as the preview gives it. */
const getSample = (column: string) => {
	const kind = props.columns.find((row) => row.name === column)?.kind;
	const value = props.records
		.map((record) => record.values[column])
		.find((item) => item != null && item !== "");
	if (value == null || (Array.isArray(value) && !value.length)) return "";
	if (kind === "html") return value.text ? `“${value.text}”` : "";
	if (kind === "date") return new Date(value).toLocaleDateString();
	return Array.isArray(value) ? value.join(", ") : String(value);
};

const getPolicy = (fieldname: string): Policy => {
	if (createMissing.value.includes(fieldname)) return "create";
	return fieldname in defaults.value ? "use" : "empty";
};

const getRow = (field: Field) => {
	const column = getColumn(field.fieldname);
	return {
		field,
		columns: props.columns,
		column,
		sample: column ? getSample(column) : "",
		problem: props.check?.problems.find((problem) => problem.field === field.fieldname)?.message,
		unmatched: props.check?.unmatched[field.fieldname] ?? [],
		gap: props.check?.gaps[field.fieldname] ?? 0,
		read: props.read,
		empty: column ? props.read - (props.filled[column] ?? 0) : props.read,
		policy: getPolicy(field.fieldname),
		defaultValue: defaults.value[field.fieldname],
		canCreate: Boolean(props.check?.can_create[field.fieldname]),
		targetLabel:
			collections.value.find((row) => row.name === field.links_to)?.label ?? field.links_to ?? "",
	};
};

/** A column fills one field, so picking it for this field takes it from any other. */
const setColumn = (fieldname: string, column: string) => {
	const rest = Object.entries(fieldMap.value).filter(
		([key, value]) => value !== fieldname && key !== column,
	);
	fieldMap.value = Object.fromEntries(column ? [...rest, [column, fieldname]] : rest);
};

const setPolicy = (fieldname: string, policy: Policy) => {
	const { [fieldname]: _dropped, ...rest } = defaults.value;
	defaults.value = policy === "use" ? { ...rest, [fieldname]: null } : rest;
	const others = createMissing.value.filter((name) => name !== fieldname);
	createMissing.value = policy === "create" ? [...others, fieldname] : others;
};

/** A typed new name is created, so the field joins those that create names. Picking an existing entry
 * leaves "create them" on for a mapped column's unknown names: the value then fills only the gaps. */
const setDefault = (fieldname: string, value: unknown, isNew: boolean) => {
	defaults.value = { ...defaults.value, [fieldname]: value };
	const others = createMissing.value.filter((name) => name !== fieldname);
	if (isNew) createMissing.value = [...others, fieldname];
	else if (!props.check?.unmatched[fieldname]) createMissing.value = others;
};

const getHandlers = (field: Field) => ({
	column: (column: string) => setColumn(field.fieldname, column),
	policy: (policy: Policy) => setPolicy(field.fieldname, policy),
	default: (value: unknown, isNew: boolean) => setDefault(field.fieldname, value, isNew),
});
</script>
