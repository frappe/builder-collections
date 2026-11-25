import { collections } from "../collections";
import type { CollectionImport } from "../resources";

/** What the import's server methods answer, as `preview_import` and `check_import` give it. */

/** kind is text, html, image, date, person or list */
export type ImportColumn = { name: string; label: string; kind: string };

export type ImportRecord = {
	title: string;
	slug: string;
	source_url: string | null;
	/** by column name. An html column gives its start as text, its length and its image count */
	values: Record<string, any>;
};

export type ImportPreview = {
	source: Record<string, unknown>;
	columns: ImportColumn[];
	/** null for a source read page by page, whose count is known only as it runs */
	count: number | null;
	sample_records: ImportRecord[];
	column_values: Record<string, string[]>;
	/** how many records the preview read, and how many have a value in each column */
	read: number;
	filled: Record<string, number>;
	/** the titles and slugs of the records read, which a reference to the same collection may name */
	record_names: string[];
	failures: string[];
};

export type ImportCheck = {
	field_map: Record<string, string>;
	/** each with the field it is about, so the dialog shows it in that field's row */
	problems: { field: string | null; message: string }[];
	/** the names in a reference column that no entry has, by fieldname */
	unmatched: Record<string, string[]>;
	can_create: Record<string, boolean>;
	/** how many records leave the column of a required field empty, by fieldname */
	gaps: Record<string, number>;
};

export type ImportSource = {
	value: string;
	label: string;
	icon: string;
	/** one line, under its name in the source select */
	summary: string;
	/** under the address or the file, once the source is picked */
	description: string;
	/** the file types to upload. A source without one takes an address */
	accept?: string;
};

export const IMPORT_SOURCES: ImportSource[] = [
	{
		value: "feed",
		label: "Blog",
		icon: "lucide-globe",
		summary: "From its feed or its pages",
		description: "A site or feed address.",
	},
	{
		value: "csv",
		label: "CSV",
		icon: "lucide-sheet",
		summary: "Rows with a header",
		description: "The first row names the columns. A Title column is required.",
		accept: ".csv,text/csv",
	},
	{
		value: "wordpress",
		label: "WordPress",
		icon: "lucide-file-code",
		summary: "Posts, authors, categories and tags",
		description: "In WordPress: Tools, then Export.",
		accept: ".xml",
	},
	{
		value: "medium",
		label: "Medium",
		icon: "lucide-file-archive",
		summary: "Published posts",
		description: "In Medium: Settings, then Download your information. Drafts are skipped.",
		accept: ".zip",
	},
];

export const isImportActive = (row: CollectionImport) => ["Queued", "Running"].includes(row.status);

export const getCollectionLabel = (collection: string) =>
	collections.value.find((row) => row.name === collection)?.label ?? collection;

/** "12 imported · 1 failed". Updated shows only for an import that updates, as it is 0 for every other. */
export const describeImportCounts = (row: CollectionImport) =>
	[
		`${row.imported} imported`,
		row.updated ? `${row.updated} updated` : "",
		`${row.skipped} skipped`,
		`${row.failed} failed`,
	]
		.filter(Boolean)
		.join(" · ");

/** How far an import is. A site read page by page has no total, so its bar moves without a value. */
export const getImportProgress = (row: CollectionImport | undefined) => {
	const done = row ? row.imported + row.updated + row.skipped + row.failed : 0;
	if (row?.status === "Done") return { value: 100, label: "Done", indeterminate: false };
	if (row?.status === "Failed") return { value: 100, label: "Stopped. See the log.", indeterminate: false };
	if (row?.status !== "Running") return { value: 0, label: "Queued", indeterminate: false };
	if (!row.total) return { value: 0, label: `Importing: ${done} so far`, indeterminate: true };
	return {
		value: Math.min(99, (done / row.total) * 100),
		label: `Importing ${done} of ${row.total}`,
		indeterminate: false,
	};
};

/** What an import made, and a badge only when something went wrong: amber when some records failed, red
 * when none came in or the run stopped. A clean import needs no colour. */
export const getImportResult = (row: CollectionImport) => {
	const made = row.imported + row.updated;
	const text = [
		row.imported ? `${row.imported} imported` : "",
		row.updated ? `${row.updated} updated` : "",
		row.skipped ? `${row.skipped} skipped` : "",
	]
		.filter(Boolean)
		.join(" · ");
	if (row.status === "Failed") return { text, badge: "Stopped", theme: "red" };
	if (row.failed) return { text, badge: `${row.failed} failed`, theme: made ? "amber" : "red" };
	return { text: text || "Nothing new", badge: "", theme: "" };
};

/** "now", "12 min ago", "3 h ago", or the date. Frappe gives times as "YYYY-MM-DD HH:mm:ss". */
export const getTimeAgo = (value: string, now = Date.now()) => {
	const time = new Date(value.replace(" ", "T"));
	const minutes = Math.round((now - time.getTime()) / 60000);
	if (minutes < 1) return "now";
	if (minutes < 60) return `${minutes} min ago`;
	if (minutes < 24 * 60) return `${Math.round(minutes / 60)} h ago`;
	return time.toLocaleDateString();
};

export const getDayGroup = (value: string) => {
	const day = new Date(value.replace(" ", "T")).toDateString();
	if (day === new Date().toDateString()) return "Today";
	return day === new Date(Date.now() - 86400000).toDateString() ? "Yesterday" : "Earlier";
};
