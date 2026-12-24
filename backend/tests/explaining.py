"""How the test fakes read and answer a batched explanation request."""

import json


def is_explanation(messages) -> bool:
    return bool(messages) and messages[-1]["content"].startswith("Careers:\n")


def sent_careers(content: str) -> dict[str, dict]:
    return json.loads(content.split("\n", 2)[1])


def answer_all(messages, text: str) -> str:
    return json.dumps(dict.fromkeys(sent_careers(messages[-1]["content"]), text))
