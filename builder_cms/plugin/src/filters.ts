/** One row of the Filter popover: a field, an operator, and a value, as Frappe writes a filter. */
export type Condition = [fieldname: string, operator: string, value: string];

/** A row the user is still filling in filters nothing yet. */
export const isComplete = ([fieldname, , value]: Condition) => Boolean(fieldname && value !== "");

/** Frappe's "like" needs its wildcards. A value the user typed without one matches anywhere. */
export const toFrappeFilter = ([fieldname, operator, value]: Condition) => [
	fieldname,
	operator,
	operator.includes("like") && !value.includes("%") ? `%${value}%` : value,
];

/** The same test in the browser, for a list that holds every row already. */
export const matchesCondition = (row: Record<string, unknown>, [fieldname, operator, value]: Condition) => {
	const actual = String(row[fieldname] ?? "").toLowerCase();
	const expected = value.toLowerCase().replaceAll("%", "");
	const tests: Record<string, () => boolean> = {
		"=": () => actual === expected,
		"!=": () => actual !== expected,
		like: () => actual.includes(expected),
		"not like": () => !actual.includes(expected),
		">": () => actual > expected,
		"<": () => actual < expected,
	};
	return tests[operator]?.() ?? true;
};
