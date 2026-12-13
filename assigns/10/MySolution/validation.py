"""Strict input validation, independent of Flask and storage."""
import re

from .errors import ApiError, invalid

SOURCE_BYTES = 65536
NAME_LENGTH = 120
DESCRIPTION_LENGTH = 2000
MAX_PAGE = 100
MAX_CASES = 100
MAX_RECORDS = 1000
BODY_BYTES = 262144


def identifier(value):
    if not re.fullmatch(r"[0-9a-f]{32}", value):
        invalid("ID must be an opaque service-issued ID (32 lowercase hex characters).")
    return value


def text(value, field, *, nonblank=False, chars=None, byte_limit=None):
    if not isinstance(value, str):
        invalid(f"{field} must be a string.")
    try:
        size = len(value.encode("utf-8"))
    except UnicodeEncodeError:
        invalid(f"{field} must contain valid Unicode.")
    if nonblank and not value.strip():
        invalid(f"{field} must not be blank.")
    if chars is not None and len(value) > chars:
        invalid(f"{field} exceeds {chars} characters.")
    if byte_limit is not None and size > byte_limit:
        invalid(f"{field} exceeds {byte_limit} UTF-8 bytes.")
    return value


def expected_outcome(value):
    if not isinstance(value, dict):
        invalid("expected must be an object.")
    if value.get("kind") == "value" and set(value) == {"kind", "value"}:
        return {"kind": "value", "value": text(value["value"], "expected.value", byte_limit=SOURCE_BYTES)}
    if (value.get("kind") == "error" and set(value) == {"kind", "category"}
            and value["category"] in ("syntax", "type")):
        return dict(value)
    invalid("expected must be exactly a value expectation or a syntax/type error expectation.")


def fields(body, kind):
    required = {"name"}
    if kind in ("programs", "cases"):
        required.add("source")
    if kind == "cases":
        required.add("expected")
    if not isinstance(body, dict) or not required <= set(body) or set(body) - required - {"description"}:
        invalid("Body must contain " + ", ".join(sorted(required)) + "; only description is optional.")
    name = text(body["name"], "name", nonblank=True).strip()
    result = {"name": text(name, "name", chars=NAME_LENGTH),
              "description": text(body.get("description", ""), "description", chars=DESCRIPTION_LENGTH)}
    if "source" in required:
        result["source"] = text(body["source"], "source", nonblank=True, byte_limit=SOURCE_BYTES)
    if "expected" in required:
        result["expected"] = expected_outcome(body["expected"])
    return result


def precondition(value, revision):
    if value is None:
        raise ApiError(428, "precondition_required", "Send the current ETag in If-Match.")
    if not re.fullmatch(r'"[1-9][0-9]*"', value):
        invalid('If-Match must be one strong quoted positive decimal revision, such as "1".')
    # Compare strings to avoid unbounded integer conversion on hostile headers.
    if value != f'"{revision}"':
        raise ApiError(409, "revision_conflict", "Reload the current record before changing it.",
                       current_revision=revision)


def query(args, is_list):
    allowed = {"limit", "cursor"} if is_list else set()
    if set(args) - allowed or any(len(args.getlist(key)) != 1 for key in args):
        invalid("Unknown, misplaced, or repeated query parameter.")
    limit = args.get("limit")
    if limit is not None:
        if not re.fullmatch(r"[0-9]{1,3}", limit) or not 1 <= int(limit) <= MAX_PAGE:
            invalid("limit must be an integer from 1 to 100.")
        limit = int(limit)
    cursor = args.get("cursor")
    if cursor is not None and not re.fullmatch(r"[0-9a-f]{32}", cursor):
        invalid("cursor must be a valid service-issued token.")
    return limit, cursor
