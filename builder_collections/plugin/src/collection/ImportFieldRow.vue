<template>
	<div class="grid grid-cols-[minmax(0,1fr)_1rem_minmax(0,1.4fr)] items-start gap-3 px-3 py-2.5">
		<p class="truncate pt-1.5 text-p-sm font-medium text-ink-gray-8">
			{{ field.label }}
			<span v-if="field.reqd" class="text-ink-red-6">*</span>
		</p>
		<span class="lucide-arrow-left mt-2 size-4 text-ink-gray-4" aria-hidden="true" />
		<div class="flex min-w-0 flex-col gap-1.5">
			<FormControl
				type="select"
				:options="columnOptions"
				:modelValue="column"
				@update:modelValue="(value: string) => emit('column', value)" />
			<p v-if="sample" class="truncate text-p-xs text-ink-gray-5">{{ sample }}</p>
			<p v-if="hint" class="text-p-xs text-ink-gray-5">{{ hint }}</p>
			<p v-for="line in prompts" :key="line" class="text-p-xs text-ink-amber-6">{{ line }}</p>
			<FormControl
				v-if="unmatched.length && column"
				type="select"
				:options="policyOptions"
				:modelValue="policy"
				@update:modelValue="(value: Policy) => emit('policy', value)" />
			<template v-if="needsValue">
				<ImportReferencePicker
					v-if="field.links_to"
					:field="field"
					:modelValue="defaultValue"
					:canCreate="canCreate && (!unmatched.length || policy === 'create')"
					:targetLabel="targetLabel"
					@pick="(value, isNew) => emit('default', value, isNew)" />
				<FieldInput
					v-else
					:field="{ ...field, label: '', reqd: 0 }"
					:modelValue="defaultValue"
					@update:modelValue="(value) => emit('default', value, false)" />
			</template>
		</div>
	</div>
</template>

<script setup lang="ts">
import { FormControl } from "frappe-ui";
import { computed } from "vue";
import type { Field } from "../collections";
import FieldInput from "../fields/FieldInput.vue";
import ImportReferencePicker from "./ImportReferencePicker.vue";
import type { ImportColumn } from "./importTypes";

export type Policy = "create" | "use" | "empty";

/** A field of the collection, the column that fills it, and what it lacks: one value for every entry,
 * or what to do with names its collection does not have. */
const props = defineProps<{
	field: Field;
	columns: ImportColumn[];
	column: string;
	/** the column's value in the first record that has one */
	sample: string;
	problem?: string;
	unmatched: string[];
	/** how many of the `read` records leave the column empty, when the field is required */
	gap: number;
	read: number;
	/** how many of the `read` records have no value for the field */
	empty: number;
	policy: Policy;
	defaultValue: unknown;
	canCreate: boolean;
	targetLabel: string;
}>();
const emit = defineEmits<{
	column: [column: string];
	policy: [policy: Policy];
	default: [value: unknown, isNew: boolean];
}>();

const columnOptions = computed(() => [
	{ label: "Not imported", value: "" },
	...props.columns.map((column) => ({ label: column.label, value: column.name })),
]);

const policyOptions = computed(() =>
	[
		props.canCreate && { label: `Create in ${props.targetLabel}`, value: "create" },
		{ label: "Use one entry", value: "use" },
		!props.field.reqd && { label: "Leave empty", value: "empty" },
	].filter(Boolean),
);

const shownNames = computed(() => {
	const names = props.unmatched.slice(0, 3).join(", ");
	return props.unmatched.length > 3 ? `${names} and ${props.unmatched.length - 3} more` : names;
});

/** What the row lacks, in words for this row. A problem from the server says it for any other case. */
const prompts = computed(() => {
	const label = props.field.label.toLowerCase();
	const orNew = props.field.links_to && props.canCreate ? ", or type a name" : "";
	const lines = [];
	if (props.unmatched.length && props.column)
		lines.push(`Not in ${props.targetLabel}: ${shownNames.value}`);
	if (props.gap) lines.push(`${props.gap} of ${props.read} have no ${label}. Pick one${orNew}.`);
	else if (props.column && !hint.value && (props.policy === "use" || props.defaultValue))
		lines.push(`If empty:`);
	if (!props.column && props.field.reqd && !props.defaultValue) {
		lines.push(
			props.field.links_to
				? `Not in the source. Pick one for all${orNew}.`
				: "Required. Set one value for all.",
		);
	}
	return lines.length || !props.problem ? lines : [props.problem];
});

/** An optional reference that records leave empty can take one entry. Names with no
 * entry have their own choice, which comes first. */
const canFillReference = computed(
	() =>
		Boolean(props.field.links_to) &&
		!props.field.reqd &&
		props.empty > 0 &&
		(!props.unmatched.length || props.policy === "create"),
);

const hint = computed(() => {
	if (!canFillReference.value) return "";
	if (!props.column) return "Optional. Pick one for all.";
	if (props.empty === props.read) return "Empty in the source. Pick one for all, or leave it empty.";
	return `${props.empty} of ${props.read} are empty. Pick one for them, or leave them empty.`;
});

/** One value for every entry: for a field no column fills that needs one, for records its column leaves
 * empty, or for names to stand in for. */
const needsValue = computed(() => {
	if (props.defaultValue || canFillReference.value) return true;
	return props.column ? props.policy === "use" || props.gap > 0 : Boolean(props.field.reqd);
});
</script>
