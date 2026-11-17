import { toast } from "frappe-ui";

/** A Frappe error carries the server's messages. Show the first one, or the error's own text. */
export const getErrorMessage = (error: unknown) => {
	const failure = error as { messages?: string[]; message?: string };
	return failure.messages?.[0] ?? failure.message ?? "Something went wrong.";
};

export const showError = (error: unknown) => toast.error(getErrorMessage(error));
