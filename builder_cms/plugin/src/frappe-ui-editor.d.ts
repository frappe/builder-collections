import type { Component } from "vue";

// frappe-ui/editor ships source types. Keep type-checking scoped to what this plugin uses.
type MenuItem = Record<string, unknown>;

export const Editor: Component;
export const EditorContent: Component;
export const EditorFixedMenu: Component;
export const RichTextKit: unknown;
export const Bold: MenuItem;
export const Italic: MenuItem;
export const H2: MenuItem;
export const H3: MenuItem;
export const BulletList: MenuItem;
export const OrderedList: MenuItem;
export const Blockquote: MenuItem;
export const InsertImage: MenuItem;
export const InsertLink: MenuItem;
export const Separator: MenuItem;
