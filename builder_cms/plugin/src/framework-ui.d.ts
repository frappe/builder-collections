// The build compiles @framework/ui's own source. Its types follow the frappe repo, not this plugin's
// frappe-ui declarations, so tsconfig's paths send each @framework/ui import here, to what this plugin uses.
import type { Component, Ref } from "vue";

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
	restore: (snapshot: { sort?: Sort[]; columns?: Column[] }) => void;
};

export const Filter: Component;

export const SortBy: Component;

export const QuickFilter: Component;

export const ColumnSettings: Component;
export function fetchFields(wire: { key: string }[]): string[];

export const List: Component;
export const ListFooter: Component;
