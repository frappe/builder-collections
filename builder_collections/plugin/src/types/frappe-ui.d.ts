import type { Component } from "vue";

// frappe-ui ships source types. Keep type-checking scoped to what this plugin uses.
export const Badge: Component;
export const Breadcrumbs: Component;
export const Button: Component;
export const Checkbox: Component;
export const Combobox: Component;
export const Dialog: Component;
export const Dropdown: Component;
export const FormControl: Component;
export const FormLabel: Component;
export const ItemListRow: Component;
export const LoadingIndicator: Component;
export const MultiSelect: Component;
export const Popover: Component;
export const Progress: Component;
export const ScrollArea: Component;
export const Select: Component;
export const TabButtons: Component;
export const TabList: Component;
export const TabPanel: Component;
export const Tabs: Component;
export const TabTrigger: Component;
export const TextInput: Component;
export const toast: {
	success: (message: string) => void;
	error: (message: string) => void;
};
export function createResource(options: Record<string, unknown>): any;
export function getCachedResource(cacheKey: unknown): any;
export function createListResource(options: Record<string, unknown>): any;
export function call<T = any>(method: string, params?: Record<string, unknown>): Promise<T>;
export function upload(file: File, options?: Record<string, unknown>): Promise<{ file_url: string }>;
