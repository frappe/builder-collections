<template>
	<div v-if="field.fieldtype === 'Table MultiSelect'" class="flex flex-col gap-1.5">
		<span class="text-xs text-ink-gray-5">{{ label }}</span>
		<MultiSelect
			:options="references"
			:modelValue="pickedNames"
			placeholder="Pick entries"
			:disabled="disabled"
			@update:modelValue="pickNames" />
	</div>
	<RichTextInput
		v-else-if="field.fieldtype === 'Text Editor'"
		:label="label"
		:modelValue="modelValue"
		:disabled="disabled"
		@update:modelValue="(value: string) => emit('update:modelValue', value)" />
	<div v-else-if="field.fieldtype === 'Attach Image'" class="flex flex-col gap-2">
		<FormControl
			:label="label"
			:modelValue="modelValue"
			placeholder="/files/cover.png"
			:disabled="disabled"
			@update:modelValue="(value: string) => emit('update:modelValue', value)" />
		<img
			v-if="modelValue"
			:src="modelValue"
			alt=""
			class="max-h-40 self-start rounded-4 border border-outline-gray-1" />
	</div>
	<FormControl
		v-else
		:type="inputType"
		:label="label"
		:options="field.fieldtype === 'Link' ? references : undefined"
		:modelValue="modelValue"
		:disabled="disabled"
		@update:modelValue="(value: unknown) => emit('update:modelValue', value)" />
</template>

<script setup lang="ts">
import { FormControl, MultiSelect } from "frappe-ui";
import { computed } from "vue";
import { collections, isMapped, type Field } from "../collections";
import { getReferencesResource } from "../resources";
import RichTextInput from "./RichTextInput.vue";

const props = defineProps<{ field: Field; modelValue: any; disabled?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: unknown] }>();

const INPUT_TYPES: Record<string, string> = {
	"Small Text": "textarea",
	Date: "date",
	Int: "number",
	Check: "checkbox",
	Link: "select",
};

const label = computed(() => (props.field.reqd ? `${props.field.label} *` : props.field.label));
const inputType = computed(() => INPUT_TYPES[props.field.fieldtype] ?? "text");

/** A multi-reference is a list of child rows, each with one `entry`. */
const pickedNames = computed(() => (props.modelValue ?? []).map((row: { entry: string }) => row.entry));
const pickNames = (names: string[]) =>
	emit(
		"update:modelValue",
		names.map((entry) => ({ entry })),
	);

/** The entries a reference can pick, from a cached resource, so a revisit lists them at once. */
const referencesResource = (() => {
	const linksTo = props.field.links_to;
	if (!linksTo) return null;
	const target = collections.value.find((row) => row.name === linksTo);
	return getReferencesResource(linksTo, Boolean(target && !isMapped(target)));
})();
const references = computed(() => {
	const rows = (referencesResource?.data ?? []).map((row) => ({
		label: row.title || row.name,
		value: row.name,
	}));
	return props.field.fieldtype === "Link" ? [{ label: "", value: "" }, ...rows] : rows;
});
</script>
