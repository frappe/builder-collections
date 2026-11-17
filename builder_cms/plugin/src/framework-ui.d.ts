// Builder shares Frappe's list view modules. Keep type-checking scoped to what this plugin uses.
declare module "@framework/ui/ListView" {
	import type { Ref } from "vue";

	export type FilterCondition = { fieldname: string; operator: string; value: unknown; field?: object };
	export type Sort = { fieldname: string; direction: "asc" | "desc" };
	export type Column = { fieldname: string; label: string; width?: string };

	export function useListView(doctype: string): {
		filters: { conditions: Ref<FilterCondition[]>; wire: Ref<unknown[]> };
		sort: { by: Ref<Sort[]>; orderBy: Ref<string> };
		quickFilter: { fields: Ref<{ fieldname: string }[]>; customizing: Ref<boolean> };
		columns: {
			shown: Ref<Column[]>;
			wire: Ref<{ key: string }[]>;
			isCustomized: Ref<boolean>;
			reset: () => void;
			setWidth: (fieldname: string, width: string) => void;
			resetWidth: (fieldname: string) => void;
		};
	};
}

declare module "@framework/ui/Filter" {
	export const Filter: import("vue").Component;
}

declare module "@framework/ui/SortBy" {
	export const SortBy: import("vue").Component;
}

declare module "@framework/ui/QuickFilter" {
	export const QuickFilter: import("vue").Component;
}

declare module "@framework/ui/ColumnSettings" {
	export const ColumnSettings: import("vue").Component;
	export function fetchFields(wire: { key: string }[]): string[];
}

declare module "@framework/ui/experimental/List" {
	export const List: import("vue").Component;
	export const ListFooter: import("vue").Component;
}
declare module "vuedraggable" {
	const Draggable: import("vue").Component;
	export default Draggable;
}
