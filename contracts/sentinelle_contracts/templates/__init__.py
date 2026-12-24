"""Project templates: ready-made configurations, as data. Add a YAML file here to add a template."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel, Field

from ..enums import SourceType
from ..models import ProjectConfig


class TemplateSource(BaseModel):
    """A source offered by a template. `{demo_site}` in the address is the address of the fictional demo pages."""
    name: str
    url: str
    source_type: SourceType = SourceType.STATIC_PAGE
    competitor: Optional[str] = None
    extraction_schema: Optional[dict[str, Any]] = None
    wait_for: Optional[str] = None
    country: Optional[str] = None
    currency: Optional[str] = None
    entity_type: Optional[str] = None


class ProjectTemplate(BaseModel):
    key: str
    icon: str = "layout"
    demo: bool = False                      # uses the fictional demo pages: runs without the internet
    industry: str = ""
    name: dict[str, str]                    # language -> text
    description: dict[str, str]
    config: ProjectConfig
    sources: list[TemplateSource] = Field(default_factory=list)


@lru_cache(maxsize=1)
def load_templates() -> dict[str, ProjectTemplate]:
    out = {}
    for path in sorted(Path(__file__).parent.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        data["key"] = path.stem
        data["config"] = {**data.get("config", {}), "template": path.stem}
        out[path.stem] = ProjectTemplate.model_validate(data)
    return out


def load_template(key: str) -> ProjectTemplate:
    return load_templates()[key]
