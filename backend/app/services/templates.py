import json
import re
from typing import Any

_SECRET_PATTERNS = [
    (re.compile(r"AKIA[0-9A-Z]{16}"), "Possible AWS Access Key ID detected."),
    (re.compile(r"(?i)(password|secret_key|api_key|private_key)\s*[\"']?\s*[:=]\s*[\"'][^\"']{4,}[\"']"), "Possible hardcoded secret value detected."),
    (re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"), "Private key block detected in template."),
]


def validate_template_body(body: dict[str, Any]) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not isinstance(body, dict) or not body:
        return False, ["Template body must be a non-empty JSON object."]
    if "resources" not in body and "Resources" not in body:
        errors.append("Template should define a 'resources' (or 'Resources') section.")
    serialized = json.dumps(body)
    for pattern, message in _SECRET_PATTERNS:
        if pattern.search(serialized):
            errors.append(f"SECURITY: {message} Never embed secrets in templates.")
    return len(errors) == 0, errors
