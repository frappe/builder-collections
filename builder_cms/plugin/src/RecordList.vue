<!--
  A records table styled as Frappe's own list (@framework/ui's List), for rows that are not one
  DocType: a plain sticky header and rows that are links. It fetches nothing.
-->
<template>
	<div class="flex min-h-0 flex-1 flex-col">
		<ScrollArea
			v-if="rows.length"
			orientation="both"
			viewportClass="overscroll-y-none"
			class="min-h-0 flex-1">
			<List
				divider="full"
				:columns="columns.map((column) => column.width ?? 'minmax(0,1fr)')"
				:rowHeight="40"
				:style="{ '--list-row-padding-x': '0.5rem' }"
				class="flex w-max min-w-full flex-col">
				<ListHeader class="sticky top-0 z-10 bg-surface-base">
					<ListHeaderCell v-for="column in columns" :key="column.key" class="min-w-0">
						{{ column.label }}
					</ListHeaderCell>
				</ListHeader>

				<ListRow
					v-for="row in rows"
					:key="row[rowKey]"
					:value="row[rowKey]"
					:href="getHref?.(row)"
					@click="(event: MouseEvent) => open(event, row)">
					<ListCell v-for="column in columns" :key="column.key">
						<slot name="cell" :row="row" :column="column" :value="row[column.key]">
							<div class="truncate text-base text-ink-gray-8">
								{{ row[column.key] ?? "" }}
							</div>
						</slot>
					</ListCell>
				</ListRow>
			</List>
		</ScrollArea>
		<div v-else class="flex min-h-0 flex-1 items-center justify-center">
			<slot name="empty" />
		</div>
	</div>
</template>

<script setup lang="ts" generic="Row extends Record<string, any>">
import { ScrollArea } from "frappe-ui";
import { List, ListCell, ListHeader, ListHeaderCell, ListRow } from "frappe-ui/list";

export type RecordColumn = { key: string; label: string; width?: string };

withDefaults(
	defineProps<{
		columns: RecordColumn[];
		rows: Row[];
		rowKey?: string;
		/** a row's real URL, so a modified click opens it in a new tab */
		getHref?: (row: Row) => string;
	}>(),
	{ rowKey: "name", getHref: undefined },
);
const emit = defineEmits<{ open: [row: Row] }>();

/** A plain click opens the record here. A click with a modifier key keeps the browser's own link behavior. */
const open = (event: MouseEvent, row: Row) => {
	if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return;
	event.preventDefault();
	emit("open", row);
};
</script>
