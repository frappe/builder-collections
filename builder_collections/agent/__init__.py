"""What Bob, Builder's AI agent, can do in the app: tools, the actions they propose, and context."""

import json


def as_json(value) -> str:
	"""A tool's answer to Bob. Dates and other values JSON lacks become text."""
	return json.dumps(value, default=str)
