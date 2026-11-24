<template>
	<div v-if="field.fieldtype === 'Table MultiSelect'" class="flex flex-col gap-1.5">
		<span class="text-xs text-ink-gray-5">{{ label }}</span>
		<MultiSelect
			:options="references"
			:modelValue="pickedNames"
			placeholder="Pick entries"
			:disabled="disabled"
			@update:modelValue="pickNames"
		/>
	</div>
	<RichTextInput
		v-else-if="field.fieldtype === 'Text Editor'"
		:label="label"
		:modelValue="modelValue"
		:disabled="disabled"
		@update:modelValue="(value: string) => emit('update:modelValue', value)"
	/>
	<ImageInput
		v-else-if="field.fieldtype === 'Attach Image'"
		:label="label"
		:modelValue="modelValue"
		:disabled="disabled"
		@update:modelValue="(value: string) => emit('update:modelValue', value)"
	/>
	<Combobox
		v-else-if="field.fieldtype === 'Link'"
		class="w-full"
		:label="label"
		:options="references"
		:modelValue="modelValue || null"
		placeholder="Pick an entry"
		:disabled="disabled"
		@update:modelValue="(value: string | null) => emit('update:modelValue', value ?? '')"
	/>
	<FormControl
		v-else
		:type="inputType"
		:label="label"
		:modelValue="modelValue"
		:disabled="disabled"
		@update:modelValue="(value: unknown) => emit('update:modelValue', value)"
	/>
</template>

<script setup lang="ts">
import { Combobox, FormControl, MultiSelect } from "frappe-ui";
import { computed } from "vue";
import type { Field } from "../collections";
import { getReferencesResource } from "../resources";
import ImageInput from "./ImageInput.vue";
import RichTextInput from "./RichTextInput.vue";

const props = defineProps<{ field: Field; modelValue: any; disabled?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: unknown] }>();

const INPUT_TYPES: Record<string, string> = {
	"Small Text": "textarea",
	Date: "date",
	Int: "number",
	Check: "checkbox",
};

const label = computed(() => (props.field.reqd ? `${props.field.label} *` : props.field.label));
const inputType = computed(() => INPUT_TYPES[props.field.fieldtype] ?? "text");

/** A multi-reference is a list of entry names. */
const pickedNames = computed<string[]>(() => props.modelValue ?? []);
const pickNames = (names: string[]) => emit("update:modelValue", names);

/** The entries a reference can pick, from a cached resource, so a revisit lists them at once. */
const referencesResource = props.field.links_to
	? getReferencesResource(props.field.links_to)
	: null;
const references = computed(() =>
	(referencesResource?.data ?? []).map((row) => ({
		label: row.title || row.name,
		value: row.name,
	}))
);
</script>
