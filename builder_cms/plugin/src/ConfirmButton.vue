<template>
	<Button
		theme="red"
		:variant="isArmed ? 'solid' : 'subtle'"
		:icon-left="icon ? lucideIcon(icon) : undefined"
		:label="isArmed ? 'Click again to confirm' : label"
		:loading="loading"
		@click="click" />
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Button } from "frappe-ui";
import { onBeforeUnmount, ref } from "vue";

/** A destructive action without a dialog: the first click arms it, and a second click within a few seconds runs it. */
/** `icon` is a lucide icon name. */
defineProps<{ label: string; icon?: string; loading?: boolean }>();
const emit = defineEmits<{ confirm: [] }>();

const ARMED_MS = 4000;
const isArmed = ref(false);
let timer: ReturnType<typeof setTimeout> | undefined;

const click = () => {
	clearTimeout(timer);
	if (isArmed.value) {
		isArmed.value = false;
		emit("confirm");
		return;
	}
	isArmed.value = true;
	timer = setTimeout(() => (isArmed.value = false), ARMED_MS);
};

onBeforeUnmount(() => clearTimeout(timer));
</script>
