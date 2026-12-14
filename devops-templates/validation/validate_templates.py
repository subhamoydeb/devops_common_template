from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_ROOT = REPOSITORY_ROOT / "devops-templates"
TOKEN_PATTERN = re.compile(r"\{\{([^{}]+)\}\}")


def yaml_text(path: Path) -> str:
    content = path.read_text(encoding="utf-8-sig")
    if path.name == "ExampleApi-deployment.yml":
        content = TOKEN_PATTERN.sub(
            lambda match: "1" if match.group(1) == "replicaCount" else "placeholder",
            content,
        )
    return content


def collect_template_references(value: Any) -> list[str]:
    references: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "template" and isinstance(child, str):
                references.append(child)
            references.extend(collect_template_references(child))
    elif isinstance(value, list):
        for child in value:
            references.extend(collect_template_references(child))
    return references


def main() -> int:
    errors: list[str] = []
    yaml_files = sorted(
        list(TEMPLATE_ROOT.rglob("*.yml")) + list(TEMPLATE_ROOT.rglob("*.yaml"))
    )

    if not yaml_files:
        print(f"ERROR: no YAML files found under {TEMPLATE_ROOT}", file=sys.stderr)
        return 1

    for path in yaml_files:
        try:
            documents = list(yaml.safe_load_all(yaml_text(path)))
        except yaml.YAMLError as error:
            errors.append(f"{path.relative_to(REPOSITORY_ROOT)}: {error}")
            continue

        if not documents or any(not isinstance(document, dict) for document in documents):
            errors.append(
                f"{path.relative_to(REPOSITORY_ROOT)}: expected one or more YAML mappings"
            )
            continue

        for document in documents:
            for reference in collect_template_references(document):
                template_path = reference.split("@", 1)[0]
                target = REPOSITORY_ROOT / template_path
                if "@" not in reference and not target.is_file():
                    errors.append(
                        f"{path.relative_to(REPOSITORY_ROOT)}: "
                        f"template reference does not exist: {reference}"
                    )

    for path in sorted(TEMPLATE_ROOT.rglob("*.json")):
        try:
            json.loads(path.read_text(encoding="utf-8-sig"))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            errors.append(f"{path.relative_to(REPOSITORY_ROOT)}: invalid JSON: {error}")

    if errors:
        print("Template validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print(f"Validated YAML syntax and local template references in {len(yaml_files)} files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
