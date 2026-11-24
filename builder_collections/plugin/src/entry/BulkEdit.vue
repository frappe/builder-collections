<!-- Desk's Bulk Edit: one field set to one value on every selected entry -->
<template>
	<div class="flex flex-wrap items-end gap-2 border-b border-outline-gray-1 px-5 py-3">
		<div class="w-48">
			<Combobox
				:modelValue="fieldname || null"
				label="Field"
				placeholder="Pick a field"
				:options="options"
				@update:modelValue="(value: string | null) => (fieldname = value ?? '')"
			/>
		</div>
		<div v-if="field" class="w-64">
			<FieldInput :key="field.fieldname" v-model="value" :field="field" />
		</div>
		<Button
			variant="solid"
			:label="`Update ${names.length} ${names.length === 1 ? 'entry' : 'entries'}`"
			:loading="isSaving"
			:disabled="!field"
			@click="update"
		/>
		<Button label="Cancel" @click="emit('close')" />
	</div>
</template>

<script setup lang="ts">
import { Button, call, Combobox, toast } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { isMapped, type Collection, type Field } from "../collections";
import { showError } from "../errors";
import FieldInput from "../fields/FieldInput.vue";
import { callEntriesMethod } from "../resources";

const props = defineProps<{ collection: Collection; fields: Field[]; names: string[] }>();
const emit = defineEmits<{ close: []; updated: [] }>();

/** A multi-reference holds several entries, which a bulk update does not set. */
const editable = computed(() =>
	props.fields.filter((field) => field.fieldtype !== "Table MultiSelect")
);
const options = computed(() =>
	editable.value.map((field) => ({ label: field.label, value: field.fieldname }))
);
const fieldname = ref("");
const value = ref<unknown>(null);
const isSaving = ref(false);
const field = computed(() => editable.value.find((row) => row.fieldname === fieldname.value));

watch(fieldname, () => (value.value = null));

/** Frappe updates fewer than 20 records of a DocType at once and queues the rest. */
const updateRecords = async (data: Record<string, unknown>) => {
	const failed = await call(
		"frappe.desk.doctype.bulk_update.bulk_update.submit_cancel_or_update_docs",
		{
			doctype: props.collection.name,
			docnames: props.names,
			action: "update",
			data,
		}
	);
	if (failed?.length) throw new Error(`Could not update ${failed.join(", ")}`);
	toast.success(props.names.length < 20 ? "Updated" : "The update runs in the background");
};

const update = async () => {
	isSaving.value = true;
	try {
		const data = { [fieldname.value]: value.value ?? null };
		if (isMapped(props.collection)) await updateRecords(data);
		else {
			await callEntriesMethod("update_entries", {
				collection: props.collection.name,
				names: props.names,
				values: data,
			});
			toast.success("Updated");
		}
		emit("updated");
	} catch (error) {
		showError(error);
	} finally {
		isSaving.value = false;
	}
};
</script>
