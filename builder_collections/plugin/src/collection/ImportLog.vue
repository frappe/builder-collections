<template>
	<pre
		v-if="status === 'Failed'"
		class="whitespace-pre-wrap p-3 font-mono text-[11px] leading-snug text-ink-gray-7"
		>{{ log }}</pre>
	<!-- the plugin leaves out the base styles, so a list keeps the browser padding unless it says so -->
	<ul v-else class="m-0 list-none divide-y divide-outline-gray-1 p-0">
		<li v-for="(line, index) in lines" :key="index" class="flex min-w-0 flex-col gap-0.5 px-3 py-2">
			<a
				v-if="line.url"
				:href="line.url"
				target="_blank"
				rel="noopener noreferrer"
				class="truncate text-p-sm font-medium text-ink-gray-8 hover:underline">
				{{ line.label }}
			</a>
			<span class="text-p-xs text-ink-gray-6">{{ line.message }}</span>
		</li>
	</ul>
</template>

<script setup lang="ts">
import { computed } from "vue";

/** An import's log: one line per record or image the import could not take, as `<address>: <reason>`.
 * A failed import's log is its traceback, so it shows as it is. */
const props = defineProps<{ log: string; status: string }>();

// "Image https://…: reason" for an image, "https://…: reason" for a record
const LINE_RE = /^(Image )?(https?:\/\/.+?): (.*)$/;

const getLabel = (url: string, isImage: boolean) => {
	try {
		const { host, pathname } = new URL(url);
		const path = decodeURIComponent(pathname);
		return isImage ? `Image ${path.split("/").pop() || host}` : `${host}${path}`;
	} catch {
		return url;
	}
};

const lines = computed(() =>
	props.log
		.split("\n")
		.filter((line) => line.trim())
		.map((line) => {
			const match = line.match(LINE_RE);
			if (!match) return { url: "", label: "", message: line };
			const [, image, url, message] = match;
			return { url, label: getLabel(url, Boolean(image)), message };
		}),
);
</script>
