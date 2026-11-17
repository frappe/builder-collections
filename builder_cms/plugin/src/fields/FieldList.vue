<!-- A collection's fields as the entry form shows them. Click a field to edit it in the panel. Drag it by its handle to reorder it. -->
<template>
	<Draggable
		v-model="fields"
		:itemKey="(field: DraftField) => field.key"
		handle=".field-drag-handle"
		:disabled="readOnly"
		:move="canMove"
		class="flex flex-col gap-1">
		<template #item="{ element: field }">
			<div
				class="group relative rounded-lg border p-3"
				:class="[
					selectedKey === field.key ? 'border-outline-gray-4' : 'border-transparent',
					isEditable(field) && 'cursor-pointer hover:border-outline-gray-2',
				]"
				:role="isEditable(field) ? 'button' : undefined"
				:tabindex="isEditable(field) ? 0 : undefined"
				@click="isEditable(field) && emit('select', field.key)"
				@keydown.enter.self="isEditable(field) && emit('select', field.key)">
				<div class="pointer-events-none" inert>
					<FieldInput
						:key="`${field.fieldtype}:${field.linksTo ?? ''}`"
						:field="toField(field)"
						:modelValue="null"
						disabled />
				</div>
				<div class="absolute right-2 top-2 flex items-center gap-1 text-ink-gray-4">
					<component
						:is="lucideIcon('lucide-lock')"
						v-if="field.isStandard"
						class="size-3.5"
						aria-label="Every collection has this field" />
					<span
						v-else-if="!readOnly"
						class="field-drag-handle flex size-5 cursor-grab items-center justify-center opacity-0 group-hover:opacity-100"
						aria-label="Drag to reorder"
						@click.stop>
						<component :is="lucideIcon('lucide-grip-vertical')" class="size-3.5" />
					</span>
				</div>
			</div>
		</template>
	</Draggable>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import Draggable from "vuedraggable";
import { toField, type DraftField } from "../collectionDraft";
import FieldInput from "./FieldInput.vue";

/** A mapped collection's fields change in Desk, so its list only shows them. */
const props = defineProps<{ readOnly?: boolean; selectedKey: string }>();
const fields = defineModel<DraftField[]>({ required: true });
const emit = defineEmits<{ select: [key: string] }>();

/** Title and Slug have no settings, and stay first. */
const isEditable = (field: DraftField) => !props.readOnly && !field.isStandard;
const canMove = (event: { relatedContext: { element?: DraftField } }) =>
	!event.relatedContext.element?.isStandard;
</script>
