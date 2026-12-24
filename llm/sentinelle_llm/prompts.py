"""Prompts are files: prompts/<name>.md, with a version in the first line and {{variables}} in the text."""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

FOLDER = Path(__file__).parent / "prompts"


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    text: str

    @property
    def id(self) -> str:
        return f"{self.name}@{self.version}"

    def render(self, **values: str) -> str:
        wanted = set(re.findall(r"{{(\w+)}}", self.text))
        if wanted != set(values):
            raise ValueError(f"prompt {self.name} needs {sorted(wanted)}, got {sorted(values)}")
        # One pass: a value that contains {{...}} is not expanded again.
        return re.sub(r"{{(\w+)}}", lambda m: values[m.group(1)], self.text)


@lru_cache
def load_prompt(name: str) -> Prompt:
    head, _, text = (FOLDER / f"{name}.md").read_text(encoding="utf-8").partition("\n")
    m = re.fullmatch(r"<!-- version: ([\w.-]+) -->", head.strip())
    if not m:
        raise ValueError(f"prompts/{name}.md must start with <!-- version: N -->")
    return Prompt(name, m.group(1), text.strip())


def untrusted(text: str) -> str:
    """Wrap web or document text so that it cannot close its own frame."""
    return "<untrusted>\n" + re.sub(r"</?\s*untrusted\s*>", "", text, flags=re.I) + "\n</untrusted>"
