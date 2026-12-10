<template>
	<!-- a narrow screen has no room beside the chat, so it covers the screen -->
	<div
		class="relative h-full shrink-0 border-l border-outline-gray-1 bg-surface-base md:w-[--pane-width] max-md:fixed max-md:inset-0 max-md:z-40 max-md:border-l-0"
		:style="{ '--pane-width': `${width}px` }">
		<!-- as Builder's panel resizer -->
		<div
			class="absolute left-0 top-0 z-10 h-full w-1 hover:cursor-ew-resize max-md:hidden"
			:class="{ 'bg-surface-gray-3': isResizing }"
			@pointerdown.prevent="startResize" />
		<AIChatPanel
			:suggestions="SUGGESTIONS"
			:screen-context="screenContext"
			placeholder="Ask about collections, or type / for commands">
			<template #actions>
				<Button
					variant="ghost"
					size="sm"
					:icon="lucideIcon('lucide-x')"
					tooltip="Close"
					aria-label="Close"
					@click="isBobOpen = false" />
			</template>
		</AIChatPanel>
	</div>
</template>

<script setup lang="ts">
import { AIChatPanel, lucideIcon } from "builder";
import { Button } from "frappe-ui";
import { isBobOpen } from "./bob";
import { usePaneWidth } from "./paneWidth";

defineProps<{ screenContext: () => Record<string, unknown> }>();

const SUGGESTIONS = [
	{
		label: "Make a blog",
		prompt: "Make a Blog Posts collection with a cover image, a summary, rich text content and an author from a new Authors collection.",
	},
	{ label: "Import my blog", prompt: "Import the posts of my blog into a collection. Its address is " },
	{ label: "List the drafts", prompt: "List the entries that are not published, in every collection." },
];

// the chat's own minimum, as in the editor's left panel
const MIN_WIDTH = 300;

const { width, isResizing, startResize } = usePaneWidth({
	storageKey: "builder_collections:bobPanelWidth",
	initial: 380,
	min: MIN_WIDTH,
	getMax: () => window.innerWidth / 2,
	handle: "left",
});
</script>
