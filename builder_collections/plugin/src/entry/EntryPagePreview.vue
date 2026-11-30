<template>
	<div class="relative flex min-w-0 flex-1 flex-col bg-surface-gray-1">
		<!-- as Builder's floating preview toolbar -->
		<div
			class="absolute bottom-4 left-1/2 z-10 flex -translate-x-1/2 items-center gap-1 rounded-6 border border-outline-gray-2 bg-surface-base p-1 shadow-xl">
			<Button
				v-for="option in DEVICE_OPTIONS"
				:key="option.value"
				:variant="deviceName === option.value ? 'subtle' : 'ghost'"
				size="sm"
				:icon="option.icon"
				:aria-label="option.label"
				:tooltip="option.label"
				@click="deviceName = option.value" />
			<div class="mx-1 h-4 border-l border-outline-gray-2" />
			<Button
				v-if="canEdit"
				variant="ghost"
				size="sm"
				:icon="lucideIcon('lucide-pencil')"
				aria-label="Edit Template Page"
				tooltip="Edit Template Page"
				@click="emit('edit')" />
			<Button
				variant="ghost"
				size="sm"
				:icon="lucideIcon('lucide-eye-off')"
				aria-label="Hide Preview"
				tooltip="Hide Preview"
				@click="emit('hide')" />
		</div>
		<!-- Fill keeps a thin margin under the floating toolbar. A device keeps room for it at the bottom, and as much at the top, so the device stays centered -->
		<div
			ref="pane"
			class="flex min-h-0 flex-1 items-center justify-center overflow-hidden"
			:class="deviceName === 'fill' ? 'p-2' : 'px-6 py-16'">
			<p v-if="failure" class="self-center text-base text-ink-gray-5">{{ failure }}</p>
			<div
				v-else
				class="box-content shrink-0 overflow-hidden rounded-4 border border-outline-gray-2 bg-white shadow-sm"
				:style="{ width: `${device.width * scale}px`, height: `${device.height * scale}px` }">
				<iframe
					ref="frame"
					title="Page preview"
					class="origin-top-left border-0"
					:srcdoc="html"
					:style="{
						width: `${device.width}px`,
						height: `${device.height}px`,
						transform: `scale(${scale})`,
					}"
					@load="restoreScroll" />
			</div>
		</div>
	</div>
</template>

<script setup lang="ts">
import { lucideIcon } from "builder";
import { Button } from "frappe-ui";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import type { Collection } from "../collections";
import { onListUpdate } from "../resources";

/**
 * The collection's template page with the entry as the form holds it, before Save. Each device keeps
 * the width of Builder's own preview and a screen's shape, scaled down to fit.
 */
/** `entry` is the form as it stands, before Save. `canEdit` shows the button that edits the template page. */
const props = defineProps<{ collection: Collection; entry: Record<string, unknown>; canEdit: boolean }>();
const emit = defineEmits<{ edit: []; hide: [] }>();

const DEVICES = {
	desktop: { label: "Desktop", icon: "lucide-monitor", width: 1400, height: 875 },
	tablet: { label: "Tablet", icon: "lucide-tablet", width: 800, height: 1067 },
	mobile: { label: "Mobile", icon: "lucide-smartphone", width: 420, height: 910 },
	// the page takes the whole pane at full size, so its breakpoints follow the pane as it is resized
	fill: { label: "Fill", icon: "lucide-maximize-2", width: 0, height: 0 },
};
const DEVICE_OPTIONS = Object.entries(DEVICES).map(([value, device]) => ({
	value: value as keyof typeof DEVICES,
	label: device.label,
	icon: lucideIcon(device.icon),
}));
const deviceName = ref<keyof typeof DEVICES>("fill");

const pane = ref<HTMLElement | null>(null);
const paneSize = ref({ width: 0, height: 0 });
// the frame's border sits outside the page, so a filling page leaves room for it
const BORDER = 2;
const device = computed(() =>
	deviceName.value === "fill"
		? { width: paneSize.value.width - BORDER, height: paneSize.value.height - BORDER }
		: DEVICES[deviceName.value],
);
const scale = computed(() =>
	Math.min(
		(paneSize.value.width - BORDER) / device.value.width,
		(paneSize.value.height - BORDER) / device.value.height,
		1,
	),
);
const observer = new ResizeObserver(([entry]) => {
	paneSize.value = { width: entry.contentRect.width, height: entry.contentRect.height };
});
onMounted(() => pane.value && observer.observe(pane.value));
onBeforeUnmount(() => observer.disconnect());

const html = ref("");
const failure = ref("");
const frame = ref<HTMLIFrameElement | null>(null);
// a new render reloads the frame, so it opens where the user had scrolled to
let scrollTop = 0;
const restoreScroll = () => frame.value?.contentWindow?.scrollTo(0, scrollTop);

/** Frappe's error JSON carries the server's message. */
const readFailure = async (response: Response) => {
	const body = await response.json().catch(() => ({}));
	const [first] = JSON.parse(body._server_messages ?? "[]");
	return first ? JSON.parse(first).message : `The preview failed (${response.status}).`;
};

let latest = 0;
const render = async () => {
	const request = ++latest;
	const response = await fetch("/api/method/builder_collections.api.get_entry_preview_html", {
		method: "POST",
		headers: { "Content-Type": "application/json", "X-Frappe-CSRF-Token": (window as any).csrf_token },
		body: JSON.stringify({ collection: props.collection.name, entry: props.entry }),
	});
	// a slower answer to an older edit never replaces a newer one
	if (request !== latest) return;
	failure.value = response.ok ? "" : await readFailure(response);
	scrollTop = frame.value?.contentWindow?.scrollY ?? 0;
	if (response.ok) html.value = await response.text();
};

// renders at once, then after a pause in typing
let timer: ReturnType<typeof setTimeout> | undefined;
watch(
	() => props.entry,
	() => {
		clearTimeout(timer);
		timer = setTimeout(render, 400);
	},
	{ deep: true },
);
onMounted(render);
onBeforeUnmount(() => clearTimeout(timer));

// the template page's draft, saved in the editor or by Bob, and the components any page may use
onListUpdate(
	() => ["Builder Page"],
	(pages) => pages.includes(props.collection.template_page) && render(),
);
onListUpdate(() => ["Builder Component"], render);
</script>
