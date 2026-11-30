<!-- Desk's Bulk Edit: one field set to one value on every selected entry -->
<template>
	<Dialog v-model:open="open" :title="`Edit ${count}`" size="md">
		<div class="-mx-1 flex max-h-[60vh] flex-col gap-5 overflow-y-auto px-1 pb-1">
			<Combobox
				class="w-full"
				:modelValue="fieldname || null"
				label="Field"
				placeholder="Pick a field"
				:options="options"
				@update:modelValue="(picked: string | null) => (fieldname = picked ?? '')" />
			<Select
				v-if="field?.fieldtype === 'Check'"
				:key="`check-${field.fieldname}`"
				v-model="value"
				class="w-full"
				:label="field.label"
				placeholder="Pick a value"
				:options="checkOptions" />
			<FieldInput v-else-if="field" :key="field.fieldname" v-model="value" :field="field" />
			<p v-if="field && isEmpty && !needsValue" class="text-p-sm text-ink-amber-6">
				The value is empty. Update clears {{ field.label }} on {{ count }}.
			</p>
		</div>
		<template #actions>
			<div class="flex justify-end">
				<Button
					variant="solid"
					:label="`Update ${count}`"
					:loading="isSaving"
					:disabled="!field || (isEmpty && needsValue)"
					@click="update" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { Button, call, Combobox, Dialog, Select, toast } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { isMapped, type Collection, type Field } from "../collections";
import { showError } from "../errors";
import FieldInput from "../fields/FieldInput.vue";
import { callEntriesMethod } from "../resources";

const props = defineProps<{ collection: Collection; fields: Field[]; names: string[] }>();
const emit = defineEmits<{ updated: [] }>();
const open = defineModel<boolean>("open", { required: true });

// a list reload clears the selection, and must not change what an open dialog updates
const names = [...props.names];
const count = `${names.length} ${names.length === 1 ? "entry" : "entries"}`;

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

/** The rich text editor gives an empty paragraph once its text is deleted. */
const isEmpty = computed(() => ["", "<p></p>"].includes((value.value ?? "") as string));
/** A required field cannot be cleared, and a Check has no empty value. */
const needsValue = computed(() => Boolean(field.value?.reqd) || field.value?.fieldtype === "Check");
const checkOptions = computed(() => {
	const isPublished = fieldname.value === "published";
	return [
		{ label: isPublished ? "Published" : "Yes", value: 1 },
		{ label: isPublished ? "Draft" : "No", value: 0 },
	];
});

watch(fieldname, () => (value.value = null));

/** Frappe updates fewer than 20 records of a DocType at once and queues the rest. */
const updateRecords = async (data: Record<string, unknown>) => {
	const failed = await call(
		"frappe.desk.doctype.bulk_update.bulk_update.submit_cancel_or_update_docs",
		{
			doctype: props.collection.name,
			docnames: names,
			action: "update",
			data,
		}
	);
	if (failed?.length) throw new Error(`Not updated: ${failed.join(", ")}`);
	toast.success(names.length < 20 ? "Updated" : "The update runs in the background");
};

const update = async () => {
	isSaving.value = true;
	try {
		const data = { [fieldname.value]: isEmpty.value ? null : value.value };
		if (isMapped(props.collection)) await updateRecords(data);
		else {
			await callEntriesMethod("update_entries", {
				collection: props.collection.name,
				names,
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
