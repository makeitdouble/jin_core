from __future__ import annotations

import json
import re


MAX_UPDATE_LT_FACTS_MESSAGE_CHARS = 1200
LT_FACT_ID_RE = re.compile(r"^F[1-9]\d*$", re.IGNORECASE)
LT_FACT_ID_SCAN_RE = re.compile(r"\bF[1-9]\d*\b", re.IGNORECASE)
FORBIDDEN_UPDATE_LT_FACTS_NOTE_RE = re.compile(
    (
        r"\b(?:delete|erase|drop|purge|remove)\b\s+"
        r"(?:(?:the|this)\s+)?"
        r"(?:(?:lt|long[- ]term)\s+)?"
        r"(?:fact\s+)?"
        r"(?:F[1-9]\d*|fact\b|memory\b)"
    ),
    re.IGNORECASE,
)


def normalize_update_lt_fact_ids(raw_fact_ids) -> list[str] | None:
    if raw_fact_ids is None:
        return []

    if not isinstance(raw_fact_ids, list):
        return None

    fact_ids = []
    seen = set()

    for raw_fact_id in raw_fact_ids:
        fact_id = str(raw_fact_id or "").strip().upper()

        if not LT_FACT_ID_RE.fullmatch(fact_id):
            return None
        if fact_id in seen:
            continue

        seen.add(fact_id)
        fact_ids.append(fact_id)

    return fact_ids


def normalize_update_lt_message(value) -> str:
    message = " ".join(str(value or "").split()).strip()

    if not message:
        return ""

    if len(message) > MAX_UPDATE_LT_FACTS_MESSAGE_CHARS:
        return ""

    if FORBIDDEN_UPDATE_LT_FACTS_NOTE_RE.search(message):
        return ""

    return message


def _is_explicit_create_message(message: str) -> bool:
    return bool(re.match(r"^create\b", message, flags=re.IGNORECASE))


def scan_update_lt_fact_ids(message: str) -> list[str]:
    fact_ids = []
    seen = set()

    header = re.match(
        r"^(?:(?:update|merge|delete)\s+)?(?:facts?\s+)?"
        r"(F[1-9]\d*\b(?:(?:\s*(?:,|&|\+)\s*(?:and\s+)?|\s+(?:and\s+)?)F[1-9]\d*\b)*)",
        message, re.IGNORECASE,
    )
    if not header:
        return []
    for match in LT_FACT_ID_SCAN_RE.finditer(header.group(1)):
        fact_id = match.group(0).upper()
        if fact_id in seen:
            continue
        seen.add(fact_id)
        fact_ids.append(fact_id)

    return fact_ids


# Parse the operation and target header before interpreting the fact body.
_LT_EXPLICIT_WRITE_HEADER_RE = re.compile(
    r"^(?:update|merge)\s+(?:facts?\s+)?"
    r"(F[1-9]\d*\b(?:(?:\s*(?:,|&|\+)\s*(?:and\s+)?|\s+(?:and\s+)?)F[1-9]\d*\b)*)",
    re.IGNORECASE,
)
_LT_WRITE_OPERATION_RE = re.compile(r"^(update|merge)(?=\W|_|f\d|$)", re.IGNORECASE)
_LT_LEGACY_BODY_RE = re.compile(r"^\s+(?:as|by|into|so|to|using|with)\s+\S", re.IGNORECASE)
_LT_LEGACY_PROSE_RE = re.compile(r"^\s+(?!(?:and|or|[a-z]\d+)\b)[a-z]+\b", re.IGNORECASE)



def _resolve_explicit_write_targets(message: str, operation: str, supplied_ids: list[str]) -> list[str] | None:
    header = _LT_EXPLICIT_WRITE_HEADER_RE.match(message)
    if header:
        targets = list(dict.fromkeys(LT_FACT_ID_SCAN_RE.findall(header[1].upper())))
        body = message[header.end():]
        body_text = body.lstrip()
        colon_body = body_text.startswith(":") and bool(body_text[1:].strip())
        legacy_body = _LT_LEGACY_BODY_RE.match(body) or (":" not in body and _LT_LEGACY_PROSE_RE.match(body))
        if not colon_body and not legacy_body:
            return None
        if supplied_ids and set(supplied_ids) != set(targets):
            return None
    else:
        # Older structured callers supplied their targets separately and used
        # ordinary prose after the operation name, with no target header.
        prose = message[len(operation):]
        if not supplied_ids or ":" in prose or not _LT_LEGACY_PROSE_RE.match(prose):
            return None
        targets = supplied_ids

    if operation == "update":
        return targets if len(targets) == 1 else None
    return targets if len(targets) >= 2 else None



def _parse_explicit_write(message: str, operation: str, supplied_ids: list[str]) -> dict:
    targets = _resolve_explicit_write_targets(message, operation, supplied_ids)
    return {"fact_ids": targets, "message": message} if targets is not None else {}


def parse_update_lt_facts_payload(payload: str) -> dict:
    text = str(payload or "").strip()

    if not text:
        return {}

    try:
        value = json.loads(text)
    except (TypeError, ValueError):
        if text.startswith(("{", "[")):
            return {}
        message = normalize_update_lt_message(text)
        explicit = _LT_WRITE_OPERATION_RE.match(message)
        if explicit:
            return _parse_explicit_write(message, explicit[1].casefold(), [])
        if not message:
            return {}

        return {
            "fact_ids": (
                []
                if _is_explicit_create_message(message)
                else scan_update_lt_fact_ids(message)
            ),
            "message": message,
        }

    if not isinstance(value, dict):
        return {}

    fact_ids = normalize_update_lt_fact_ids(value.get("fact_ids"))
    if fact_ids is None:
        message = normalize_update_lt_message(value.get("message"))
        return {"fact_ids": [], "message": message} if _is_explicit_create_message(message) else {}

    message = normalize_update_lt_message(value.get("message"))
    explicit = _LT_WRITE_OPERATION_RE.match(message)
    if explicit:
        return _parse_explicit_write(message, explicit[1].casefold(), fact_ids)
    if not message:
        return {}

    if _is_explicit_create_message(message):
        fact_ids = []

    return {
        "fact_ids": fact_ids,
        "message": message,
    }


def build_update_lt_facts_payload(
    query: str,
    placeholder_payloads=(),
) -> str | None:
    del placeholder_payloads

    parsed = parse_update_lt_facts_payload(query)

    if not parsed:
        return None

    return json.dumps(
        parsed,
        ensure_ascii=False,
        separators=(",", ":"),
    )
