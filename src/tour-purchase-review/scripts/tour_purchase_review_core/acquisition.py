"""Deterministic MyRealTrip acquisition validation and review compilation.

The raw MCP receipts are the source of truth.  Every public operation works on
a deep copy and reparses the JSON inside each successful CallToolResult rather
than trusting a previously derived candidate projection.
"""

from __future__ import annotations

import copy
import json
import re
from datetime import date, datetime
from typing import Any, Iterator
from urllib.parse import urlsplit

from .contract import ContractError, canonical_digest, validate_start_input


ACQUISITION_SCHEMA_VERSION = "1.0"
SELECTION_SCHEMA_VERSION = "1.0"

_DERIVED_BUNDLE_FIELDS = {
    "source_digest",
    "canonical_digest",
    "canonical_request",
    "candidates",
    "limitations",
}
_PRODUCT_URL_SHAPES = {
    "experiences.myrealtrip.com": ("products", "search_or_request_alias"),
    "www.myrealtrip.com": ("traveler-experiences", "public_detail_alias"),
}
_PRICE_RE = re.compile(r"(?P<amount>[0-9][0-9,]*)\s*원\s*~")
_RATING_RE = re.compile(
    r"⭐\s*(?P<score>[0-9]+(?:\.[0-9]+)?)"
    r"(?:\s*\((?:리뷰\s*)?(?P<count>[0-9][0-9,]*)(?:개)?\))?"
)


def _dict(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ContractError("must be an object", path)
    return value


def _list(value: Any, path: str) -> list[Any]:
    if not isinstance(value, list):
        raise ContractError("must be an array", path)
    return value


def _string(value: Any, path: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        qualifier = "a string" if allow_empty else "a non-empty string"
        raise ContractError(f"must be {qualifier}", path)
    return value


def _bool(value: Any, path: str) -> bool:
    if not isinstance(value, bool):
        raise ContractError("must be a boolean", path)
    return value


def _integer(value: Any, path: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ContractError(f"must be an integer >= {minimum}", path)
    return value


def _number(value: Any, path: str, *, minimum: int = 0) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < minimum:
        raise ContractError(f"must be a number >= {minimum}", path)
    return value


def _iso_date(value: Any, path: str) -> str:
    raw = _string(value, path)
    try:
        parsed = date.fromisoformat(raw)
    except ValueError as error:
        raise ContractError("must be an ISO date in YYYY-MM-DD form", path) from error
    if parsed.isoformat() != raw:
        raise ContractError("must be an ISO date in YYYY-MM-DD form", path)
    return raw


def _iso_datetime(value: Any, path: str) -> datetime:
    raw = _string(value, path)
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as error:
        raise ContractError("must be an ISO-8601 datetime", path) from error
    if "T" not in raw or parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ContractError("must be an ISO-8601 datetime with timezone", path)
    return parsed


def _id(value: Any, path: str) -> str:
    identifier = _string(value, path)
    if not identifier.isdigit():
        raise ContractError("must be a decimal MyRealTrip gid", path)
    return identifier


def _require_acquisition_version(value: Any) -> None:
    if value == ACQUISITION_SCHEMA_VERSION:
        return
    raise ContractError(
        f"unsupported acquisition_schema_version {value!r}; "
        f"expected {ACQUISITION_SCHEMA_VERSION!r}",
        "$.acquisition_schema_version",
        code="UNSUPPORTED_ACQUISITION_SCHEMA_VERSION",
    )


def _require_selection_version(value: Any) -> None:
    if value == SELECTION_SCHEMA_VERSION:
        return
    raise ContractError(
        f"unsupported selection_schema_version {value!r}; "
        f"expected {SELECTION_SCHEMA_VERSION!r}",
        "$.selection_schema_version",
        code="UNSUPPORTED_SELECTION_SCHEMA_VERSION",
    )


def _unique_strings(value: Any, path: str) -> list[str]:
    values = _list(value, path)
    result: list[str] = []
    for index, item in enumerate(values):
        result.append(_string(item, f"{path}[{index}]"))
    if len(set(result)) != len(result):
        raise ContractError("must contain unique strings", path)
    return result


def _product_url_gid(value: Any, path: str) -> tuple[str, str]:
    raw = _string(value, path)
    parsed = urlsplit(raw)
    host = (parsed.hostname or "").lower()
    shape = _PRODUCT_URL_SHAPES.get(host)
    parts = [part for part in parsed.path.split("/") if part]
    try:
        port = parsed.port
    except ValueError as error:
        raise ContractError("must contain a valid URL port", path) from error
    if (
        parsed.scheme != "https"
        or port is not None
        or shape is None
        or len(parts) != 2
        or parts[0] != shape[0]
        or not parts[1].isdigit()
    ):
        raise ContractError(
            "must be https://experiences.myrealtrip.com/products/{gid} or "
            "https://www.myrealtrip.com/traveler-experiences/{gid}",
            path,
        )
    return parts[1], shape[1]


def _walk(value: Any, path: str = "$") -> Iterator[tuple[str, Any]]:
    yield path, value
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _walk(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _walk(item, f"{path}[{index}]")


def _strict_json_object(value: Any, path: str) -> dict[str, Any]:
    text = _string(value, path)

    def reject_constant(constant: str) -> None:
        raise ValueError(f"non-JSON numeric constant {constant}")

    def reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, item in pairs:
            if key in result:
                raise ValueError(f"duplicate key {key!r}")
            result[key] = item
        return result

    try:
        parsed = json.loads(
            text,
            parse_constant=reject_constant,
            object_pairs_hook=reject_duplicate_keys,
        )
    except (json.JSONDecodeError, ValueError) as error:
        raise ContractError("must contain exactly one strict JSON value", path) from error
    return _dict(parsed, path)


def _parse_call_result(call: dict[str, Any], call_path: str) -> dict[str, Any]:
    raw = _dict(call.get("raw_response"), f"{call_path}.raw_response")
    if "isError" in raw and _bool(
        raw.get("isError"),
        f"{call_path}.raw_response.isError",
    ):
        raise ContractError(
            "successful receipt must not contain isError=true",
            f"{call_path}.raw_response.isError",
        )
    content = _list(raw.get("content"), f"{call_path}.raw_response.content")
    parsed_text: list[dict[str, Any]] = []
    for index, raw_item in enumerate(content):
        item_path = f"{call_path}.raw_response.content[{index}]"
        item = _dict(raw_item, item_path)
        content_type = _string(item.get("type"), f"{item_path}.type")
        if content_type == "text":
            parsed_text.append(
                _strict_json_object(item.get("text"), f"{item_path}.text")
            )
    if len(parsed_text) != 1:
        raise ContractError(
            "must contain exactly one text content item holding JSON",
            f"{call_path}.raw_response.content",
        )
    parsed = parsed_text[0]
    if "success" in parsed and not _bool(
        parsed.get("success"),
        f"{call_path}.parsed.success",
    ):
        raise ContractError(
            "successful receipt payload must not contain success=false",
            f"{call_path}.parsed.success",
        )
    return parsed


def _validate_entry(data: dict[str, Any]) -> None:
    entry = _dict(data.get("entry"), "$.entry")
    kind = _string(entry.get("kind"), "$.entry.kind")
    if kind not in {"search_first", "url_first"}:
        raise ContractError("must be search_first or url_first", "$.entry.kind")
    if kind == "search_first":
        _string(entry.get("query"), "$.entry.query")
    _iso_date(entry.get("requested_date"), "$.entry.requested_date")

    participants = _list(entry.get("participants"), "$.entry.participants")
    if not participants:
        raise ContractError("must contain at least one participant", "$.entry.participants")
    participant_ids: list[str] = []
    for index, raw_participant in enumerate(participants):
        path = f"$.entry.participants[{index}]"
        participant = _dict(raw_participant, path)
        participant_ids.append(
            _string(participant.get("participant_id"), f"{path}.participant_id")
        )
        _string(participant.get("declared_type"), f"{path}.declared_type")
    if len(set(participant_ids)) != len(participant_ids):
        raise ContractError("participant_id must be unique", "$.entry.participants")

    provenance = _dict(
        entry.get("user_input_provenance"),
        "$.entry.user_input_provenance",
    )
    for field in ("kind", "source_ref", "excerpt"):
        _string(provenance.get(field), f"$.entry.user_input_provenance.{field}")


def _validate_acquisition_structure(value: Any) -> dict[str, Any]:
    data = copy.deepcopy(_dict(value, "$"))
    _require_acquisition_version(data.get("acquisition_schema_version"))
    _string(data.get("bundle_id"), "$.bundle_id")
    if "fixture_notice" in data:
        _string(data.get("fixture_notice"), "$.fixture_notice")
    _validate_entry(data)

    calls = _list(data.get("calls"), "$.calls")
    if not calls:
        raise ContractError("must contain at least one call receipt", "$.calls")
    call_ids: list[str] = []
    for index, raw_call in enumerate(calls):
        path = f"$.calls[{index}]"
        call = _dict(raw_call, path)
        call_ids.append(_string(call.get("call_id"), f"{path}.call_id"))
        _string(call.get("tool"), f"{path}.tool")
        _dict(call.get("request"), f"{path}.request")
        started_at = _iso_datetime(call.get("started_at"), f"{path}.started_at")
        completed_at = _iso_datetime(call.get("completed_at"), f"{path}.completed_at")
        if completed_at < started_at:
            raise ContractError(
                "must be at or after started_at",
                f"{path}.completed_at",
            )
        status = _string(call.get("status"), f"{path}.status")
        if status not in {"success", "failure"}:
            raise ContractError("must be success or failure", f"{path}.status")
        if status == "success":
            _parse_call_result(call, path)
        elif "error" not in call:
            raise ContractError("failure receipt must preserve error", f"{path}.error")
    if len(set(call_ids)) != len(call_ids):
        raise ContractError("call_id must be unique", "$.calls")
    return data


def _source_projection(data: dict[str, Any]) -> dict[str, Any]:
    source = copy.deepcopy(data)
    for field in _DERIVED_BUNDLE_FIELDS:
        source.pop(field, None)
    return source


def _successful_calls(
    data: dict[str, Any],
    tool: str,
) -> list[tuple[int, dict[str, Any], dict[str, Any]]]:
    result: list[tuple[int, dict[str, Any], dict[str, Any]]] = []
    for index, call in enumerate(data["calls"]):
        if call["tool"] == tool and call["status"] == "success":
            result.append((index, call, _parse_call_result(call, f"$.calls[{index}]")))
    return result


def _search_products(
    search_calls: list[tuple[int, dict[str, Any], dict[str, Any]]],
) -> list[dict[str, Any]]:
    products: list[dict[str, Any]] = []
    seen: set[str] = set()
    for call_index, call, parsed in search_calls:
        widget = _dict(parsed.get("widget"), f"$.calls[{call_index}].parsed.widget")
        children = _list(
            widget.get("children"),
            f"$.calls[{call_index}].parsed.widget.children",
        )
        for item_index, raw_item in enumerate(children):
            item_path = f"$.calls[{call_index}].parsed.widget.children[{item_index}]"
            item = _dict(raw_item, item_path)
            urls: list[tuple[str, str]] = []
            for path, raw in _walk(item, item_path):
                if not isinstance(raw, str) or not raw.startswith("https://"):
                    continue
                parsed_url = urlsplit(raw)
                if (parsed_url.hostname or "").lower() not in _PRODUCT_URL_SHAPES:
                    continue
                gid, _ = _product_url_gid(raw, path)
                urls.append((gid, raw))
            gids = {gid for gid, _ in urls}
            if not gids:
                continue
            if len(gids) != 1:
                raise ContractError("search item must reference one gid", item_path)
            gid = next(iter(gids))
            if gid in seen:
                raise ContractError("duplicate search product gid", item_path)
            seen.add(gid)

            title: str | None = None
            starting_price: dict[str, Any] | None = None
            rating: dict[str, Any] | None = None
            for path, raw in _walk(item, item_path):
                if not isinstance(raw, dict):
                    continue
                text = raw.get("value")
                if not isinstance(text, str):
                    continue
                price_match = _PRICE_RE.search(text)
                rating_match = _RATING_RE.search(text)
                if price_match and starting_price is None:
                    starting_price = {
                        "kind": "search_starting_price",
                        "amount": int(price_match.group("amount").replace(",", "")),
                        "currency": "KRW",
                        "display": text,
                        "source_path": f"{path}.value",
                    }
                elif rating_match and rating is None:
                    count = rating_match.group("count")
                    rating = {
                        "score": float(rating_match.group("score")),
                        "review_count": (
                            int(count.replace(",", "")) if count is not None else None
                        ),
                        "display": text,
                        "source_path": f"{path}.value",
                    }
                elif raw.get("type") == "Text" and raw.get("weight") == "bold" and title is None:
                    title = text
            if title is None:
                raise ContractError("search product title is missing", item_path)
            if starting_price is None:
                raise ContractError("search starting price is missing", item_path)
            if rating is None:
                raise ContractError("search rating is missing", item_path)

            first_url = urls[0][1]
            products.append(
                {
                    "product_id": gid,
                    "title": title,
                    "search_url": first_url,
                    "starting_price": starting_price,
                    "rating": rating,
                    "search_call_id": call["call_id"],
                }
            )
    return products


def _request_gid(call: dict[str, Any], call_index: int) -> str:
    path = f"$.calls[{call_index}].request"
    request = _dict(call.get("request"), path)
    gid = _id(request.get("gid"), f"{path}.gid")
    url_gid, _ = _product_url_gid(request.get("url"), f"{path}.url")
    if url_gid != gid:
        raise ContractError("URL gid must match request.gid", f"{path}.url")
    return gid


def _detail_projection(
    call_index: int,
    call: dict[str, Any],
    parsed: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    gid = _request_gid(call, call_index)
    product_urls: list[tuple[str, str, str]] = []
    for path, raw in _walk(parsed, f"$.calls[{call_index}].parsed"):
        if not isinstance(raw, str) or not raw.startswith("https://"):
            continue
        host = (urlsplit(raw).hostname or "").lower()
        if host not in _PRODUCT_URL_SHAPES:
            continue
        raw_gid, alias_kind = _product_url_gid(raw, path)
        product_urls.append((raw_gid, raw, alias_kind))
    if not product_urls:
        raise ContractError(
            "detail response must contain a supported product URL",
            f"$.calls[{call_index}].raw_response",
        )
    for raw_gid, _, _ in product_urls:
        if raw_gid != gid:
            raise ContractError(
                "detail response URL gid must match request.gid",
                f"$.calls[{call_index}].raw_response",
            )

    widget = _dict(parsed.get("widget"), f"$.calls[{call_index}].parsed.widget")
    excerpts: list[dict[str, Any]] = []
    detail_heading: str | None = None
    truncated_paths: list[str] = []
    for path, raw in _walk(widget, f"$.calls[{call_index}].parsed.widget"):
        if not isinstance(raw, dict) or raw.get("type") not in {"Title", "Text", "Caption"}:
            continue
        text = raw.get("value")
        if not isinstance(text, str) or not text.strip():
            continue
        is_truncated = "..." in text or "…" in text
        value_path = f"{path}.value"
        if is_truncated:
            truncated_paths.append(value_path)
        if detail_heading is None and raw.get("type") == "Title":
            detail_heading = text
        excerpts.append(
            {
                "text": text,
                "source_path": value_path,
                "completeness": "truncated" if is_truncated else "complete_as_returned",
                "may_support_complete_policy": not is_truncated,
            }
        )
    public_urls = [url for _, url, kind in product_urls if kind == "public_detail_alias"]
    return gid, {
        "call_id": call["call_id"],
        "completed_at": call["completed_at"],
        "public_url": (
            public_urls[0]
            if public_urls
            else f"https://www.myrealtrip.com/traveler-experiences/{gid}"
        ),
        "detail_heading": detail_heading,
        "detail_heading_role": "detail_or_option_heading_not_product_title",
        "excerpts": excerpts,
        "truncated_paths": truncated_paths,
    }


def _option_units(value: Any, path: str) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    units = _list(value, path)
    copied: list[dict[str, Any]] = []
    unit_items: dict[str, dict[str, Any]] = {}
    for unit_index, raw_unit in enumerate(units):
        unit_path = f"{path}[{unit_index}]"
        unit = _dict(raw_unit, unit_path)
        _string(unit.get("id"), f"{unit_path}.id")
        _string(unit.get("name"), f"{unit_path}.name")
        _string(unit.get("uiType"), f"{unit_path}.uiType")
        items = _list(unit.get("unitItems"), f"{unit_path}.unitItems")
        for item_index, raw_item in enumerate(items):
            item_path = f"{unit_path}.unitItems[{item_index}]"
            item = _dict(raw_item, item_path)
            item_id = _string(item.get("id"), f"{item_path}.id")
            if item_id in unit_items:
                raise ContractError("unit item id must be unique", f"{item_path}.id")
            _string(item.get("name"), f"{item_path}.name")
            _string(item.get("description"), f"{item_path}.description", allow_empty=True)
            unit_items[item_id] = {
                "unit_id": unit["id"],
                "unit_name": unit["name"],
                "uiType": unit["uiType"],
                "unit_item": copy.deepcopy(item),
            }
        copied.append(copy.deepcopy(unit))
    return copied, unit_items


def _declared_participant_category(value: str) -> str | None:
    normalized = value.strip().lower()
    if normalized in {"adult", "성인"} or normalized.startswith("adult:"):
        return "adult"
    if (
        "child" in normalized
        or "infant" in normalized
        or any(label in normalized for label in ("아동", "어린이", "유아"))
    ):
        return "child"
    return None


def _option_participant_categories(selected_units: list[dict[str, Any]]) -> set[str]:
    categories: set[str] = set()
    for selected in selected_units:
        unit_item = selected["unit_item"]
        label = f"{selected['unit_name']} {unit_item['name']}".lower()
        if "성인" in label or "adult" in label:
            categories.add("adult")
        if any(token in label for token in ("아동", "어린이", "유아", "child", "infant")):
            categories.add("child")
    return categories


def _participant_category_match(
    participants: list[dict[str, Any]],
    selected_units: list[dict[str, Any]],
) -> tuple[bool | None, list[str | None], list[str]]:
    declared = [
        _declared_participant_category(participant["declared_type"])
        for participant in participants
    ]
    option_categories = sorted(_option_participant_categories(selected_units))
    if any(category is None for category in declared) or not option_categories:
        return None, declared, option_categories
    return set(declared).issubset(option_categories), declared, option_categories


def _options_projection(
    call_index: int,
    call: dict[str, Any],
    parsed: dict[str, Any],
    requested_date: str,
    participants: list[dict[str, Any]],
) -> tuple[str, dict[str, Any]]:
    requested_quantity = len(participants)
    gid = _request_gid(call, call_index)
    request_path = f"$.calls[{call_index}].request"
    request_date = _iso_date(call["request"].get("selectedDate"), f"{request_path}.selectedDate")
    search_params = _dict(
        parsed.get("searchParams"),
        f"$.calls[{call_index}].parsed.searchParams",
    )
    raw_gid = _id(
        search_params.get("gid"),
        f"$.calls[{call_index}].parsed.searchParams.gid",
    )
    if raw_gid != gid:
        raise ContractError(
            "raw searchParams.gid must match request.gid",
            f"$.calls[{call_index}].parsed.searchParams.gid",
        )
    raw_search_date = _iso_date(
        search_params.get("selectedDate"),
        f"$.calls[{call_index}].parsed.searchParams.selectedDate",
    )
    raw_date = _iso_date(
        parsed.get("selectedDate"),
        f"$.calls[{call_index}].parsed.selectedDate",
    )
    dates = (requested_date, request_date, raw_search_date, raw_date)
    if len(set(dates)) != 1:
        differing = (
            f"$.calls[{call_index}].request.selectedDate"
            if request_date != requested_date
            else f"$.calls[{call_index}].parsed.searchParams.selectedDate"
            if raw_search_date != requested_date
            else f"$.calls[{call_index}].parsed.selectedDate"
        )
        raise ContractError("must match entry.requested_date", differing)

    requested_available = _bool(
        parsed.get("isRequestedDateAvailable"),
        f"$.calls[{call_index}].parsed.isRequestedDateAvailable",
    )
    has_options = _bool(
        parsed.get("hasAvailableOptions"),
        f"$.calls[{call_index}].parsed.hasAvailableOptions",
    )
    units, unit_items = _option_units(
        parsed.get("units"),
        f"$.calls[{call_index}].parsed.units",
    )
    raw_options = _list(
        parsed.get("options"),
        f"$.calls[{call_index}].parsed.options",
    )
    options: list[dict[str, Any]] = []
    option_ids: set[str] = set()
    for option_index, raw_option in enumerate(raw_options):
        option_path = f"$.calls[{call_index}].parsed.options[{option_index}]"
        option = _dict(raw_option, option_path)
        option_id = _string(option.get("id"), f"{option_path}.id")
        if option_id in option_ids:
            raise ContractError("option id must be unique", f"{option_path}.id")
        option_ids.add(option_id)
        _string(option.get("name"), f"{option_path}.name")
        selected_ids = _unique_strings(option.get("unitItemIds"), f"{option_path}.unitItemIds")
        selected_units: list[dict[str, Any]] = []
        for selected_index, item_id in enumerate(selected_ids):
            if item_id not in unit_items:
                raise ContractError(
                    "must reference an item in units",
                    f"{option_path}.unitItemIds[{selected_index}]",
                )
            selected_units.append(copy.deepcopy(unit_items[item_id]))
        minimum = _integer(
            option.get("minPurchaseQuantity"),
            f"{option_path}.minPurchaseQuantity",
            minimum=1,
        )
        reported_quantity = _integer(
            option.get("availablePurchaseQuantity"),
            f"{option_path}.availablePurchaseQuantity",
            minimum=0,
        )
        sale_price = _number(option.get("salePrice"), f"{option_path}.salePrice")
        currency = _string(option.get("currency"), f"{option_path}.currency")
        category_match, declared_categories, option_categories = _participant_category_match(
            participants,
            selected_units,
        )
        canonical_option = copy.deepcopy(option)
        canonical_option["selected_units"] = selected_units
        canonical_option["unit_price"] = {
            "kind": "date_option_unit_price",
            "amount": sale_price,
            "currency": currency,
        }
        canonical_option["reported_availability"] = {
            "kind": "reported_available_purchase_quantity",
            "value": reported_quantity,
            "is_seat_or_booking_guarantee": False,
        }
        canonical_option["selection_eligibility"] = {
            "requested_quantity": requested_quantity,
            "meets_minimum_purchase_quantity": requested_quantity >= minimum,
            "reported_quantity_is_nonzero": reported_quantity > 0,
            "participant_category_match": category_match,
            "declared_participant_categories": declared_categories,
            "option_participant_categories": option_categories,
        }
        options.append(canonical_option)
    return gid, {
        "call_id": call["call_id"],
        "completed_at": call["completed_at"],
        "isRequestedDateAvailable": requested_available,
        "hasAvailableOptions": has_options,
        "availabilityMessage": copy.deepcopy(parsed.get("availabilityMessage")),
        "units": units,
        "options": options,
    }


def _candidate_assessment(
    product_id: str,
    requested_date: str,
    options_projection: dict[str, Any],
    participants: list[dict[str, Any]],
    detail_excerpts: list[dict[str, Any]],
    truncated_paths: list[str],
) -> dict[str, Any]:
    confirmed: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    needs_check: list[dict[str, Any]] = []
    options = options_projection["options"]
    if (
        options_projection["isRequestedDateAvailable"]
        and options_projection["hasAvailableOptions"]
        and options
    ):
        confirmed.append(
            {
                "kind": "requested_date_options_exposed",
                "statement": f"{requested_date} 조회 응답에 option이 노출됐다.",
                "scope": {"product_id": product_id, "date": requested_date},
            }
        )
        needs_check.extend(
            [
                {
                    "kind": "booking_confirmation_not_established",
                    "statement": "option 노출은 예약 확정이 아니다.",
                },
                {
                    "kind": "actual_inventory_not_established",
                    "statement": "0보다 큰 보고 수량도 일행 전체의 결제 시점 실재고나 좌석을 보장하지 않는다.",
                },
                {
                    "kind": "checkout_total_not_established",
                    "statement": "option 단가와 수량 계산은 checkout 최종 총액이 아니다.",
                },
            ]
        )
    needs_check.append(
        {
            "kind": "participant_type_option_fit_not_established",
            "declared_types": [participant["declared_type"] for participant in participants],
            "statement": "option의 연령·참가자 표기와 최소 구매 수량만으로 실제 일행 전원의 참여 가능 여부를 확정할 수 없다.",
        }
    )
    if not options_projection["isRequestedDateAvailable"]:
        conflicts.append(
            {
                "kind": "requested_date_unavailable",
                "statement": "응답이 요청 날짜를 이용 불가로 명시했다.",
            }
        )
    if not options_projection["hasAvailableOptions"]:
        conflicts.append(
            {
                "kind": "available_options_false",
                "statement": "응답의 hasAvailableOptions가 false다.",
            }
        )
    if not options:
        conflicts.append(
            {
                "kind": "option_list_empty",
                "statement": "요청 날짜 응답에 option이 없다.",
            }
        )
    for option in options:
        if not option["selection_eligibility"]["meets_minimum_purchase_quantity"]:
            conflicts.append(
                {
                    "kind": "minimum_purchase_quantity_not_met",
                    "option_id": option["id"],
                    "requested_quantity": option["selection_eligibility"]["requested_quantity"],
                    "min_purchase_quantity": option["minPurchaseQuantity"],
                    "statement": "요청 인원이 option 최소 구매 수량보다 적다.",
                }
            )
        if not option["selection_eligibility"]["reported_quantity_is_nonzero"]:
            conflicts.append(
                {
                    "kind": "reported_available_quantity_zero",
                    "option_id": option["id"],
                    "statement": "응답이 이 option의 구매 가능 수량을 0으로 명시했다.",
                }
            )
        if option["selection_eligibility"]["participant_category_match"] is False:
            conflicts.append(
                {
                    "kind": "participant_category_mismatch",
                    "option_id": option["id"],
                    "statement": "사용자가 밝힌 성인·아동 구분과 이 option의 참가자 구분이 직접 충돌한다.",
                }
            )
    reported_999 = [
        option["id"]
        for option in options
        if option["availablePurchaseQuantity"] == 999
    ]
    if reported_999:
        needs_check.append(
            {
                "kind": "reported_quantity_999_not_seat_guarantee",
                "option_ids": reported_999,
                "reported_value": 999,
                "statement": "999는 API가 보고한 구매 가능 수량이며 실제 좌석 보장이 아니다.",
            }
        )
    if truncated_paths:
        needs_check.append(
            {
                "kind": "truncated_detail_content",
                "source_paths": copy.deepcopy(truncated_paths),
                "statement": "말줄임된 상세 구역은 전체 설명이나 완전한 취소 정책이 아니다.",
            }
        )
    if not detail_excerpts:
        needs_check.append(
            {
                "kind": "detail_content_missing",
                "statement": "상세 응답에 검토할 본문이 없어 포함·제한·취소 조건을 확인하지 못했다.",
            }
        )
    selectable = any(
        option["selection_eligibility"]["meets_minimum_purchase_quantity"]
        and option["selection_eligibility"]["reported_quantity_is_nonzero"]
        and option["selection_eligibility"]["participant_category_match"] is not False
        for option in options
    )
    global_unavailable = (
        not options_projection["isRequestedDateAvailable"]
        or not options_projection["hasAvailableOptions"]
        or not options
        or not selectable
    )
    return {
        "status": "unavailable" if global_unavailable else "reviewable",
        "confirmed": confirmed,
        "explicit_conflicts": conflicts,
        "needs_check": needs_check,
    }


def build_canonical_acquisition(value: Any) -> dict[str, Any]:
    """Rebuild search-first candidates from immutable raw MCP receipts.

    URL-first entry is part of the acquisition envelope vocabulary but needs a
    separately specified product-title source.  This first slice rejects it
    explicitly instead of silently treating a missing search join as a gid
    mismatch.
    """

    validated = _validate_acquisition_structure(value)
    source = _source_projection(validated)
    source_digest = canonical_digest(source)
    entry = source["entry"]
    if entry["kind"] == "url_first":
        raise ContractError(
            "url_first canonical acquisition is not implemented in this search-first slice",
            "$.entry.kind",
            code="URL_FIRST_NOT_IMPLEMENTED",
        )
    requested_date = entry["requested_date"]
    participant_ids = [item["participant_id"] for item in entry["participants"]]

    search_calls = _successful_calls(source, "searchTnas")
    if entry["kind"] == "search_first" and not search_calls:
        raise ContractError(
            "search_first acquisition requires a successful searchTnas receipt",
            "$.calls",
        )
    for call_index, call, _ in search_calls:
        request = _dict(call.get("request"), f"$.calls[{call_index}].request")
        request_query = _string(
            request.get("query"),
            f"$.calls[{call_index}].request.query",
        )
        if request_query != entry["query"]:
            raise ContractError(
                "must match entry.query",
                f"$.calls[{call_index}].request.query",
            )
    search_products = _search_products(search_calls)
    search_by_gid = {item["product_id"]: item for item in search_products}

    details: dict[str, dict[str, Any]] = {}
    for call_index, call, parsed in _successful_calls(source, "getTnaDetail"):
        gid, detail = _detail_projection(call_index, call, parsed)
        if gid in details:
            raise ContractError("duplicate successful detail receipt for gid", f"$.calls[{call_index}]")
        details[gid] = detail

    option_sets: dict[str, dict[str, Any]] = {}
    for call_index, call, parsed in _successful_calls(source, "getTnaOptions"):
        gid, option_set = _options_projection(
            call_index,
            call,
            parsed,
            requested_date,
            entry["participants"],
        )
        if gid in option_sets:
            raise ContractError("duplicate successful options receipt for gid", f"$.calls[{call_index}]")
        option_sets[gid] = option_set

    for gid in set(details) | set(option_sets):
        if gid not in search_by_gid:
            raise ContractError(
                "detail/options gid must exist in the search widget",
                "$.calls",
            )

    candidates: list[dict[str, Any]] = []
    for product in search_products:
        gid = product["product_id"]
        if gid not in details or gid not in option_sets:
            continue
        detail = details[gid]
        option_set = option_sets[gid]
        assessment = _candidate_assessment(
            gid,
            requested_date,
            option_set,
            entry["participants"],
            detail["excerpts"],
            detail["truncated_paths"],
        )
        checked_at = (
            option_set["completed_at"]
            if _iso_datetime(option_set["completed_at"], "$.calls.completed_at")
            >= _iso_datetime(detail["completed_at"], "$.calls.completed_at")
            else detail["completed_at"]
        )
        candidates.append(
            {
                "candidate_id": f"myrealtrip:{gid}:{requested_date}",
                "product_id": gid,
                "title": product["title"],
                "title_source": "search_widget",
                "search_url": product["search_url"],
                "canonical_url": detail["public_url"],
                "requested_date": requested_date,
                "checked_at": checked_at,
                "participant_ids": copy.deepcopy(participant_ids),
                "starting_price": copy.deepcopy(product["starting_price"]),
                "rating": copy.deepcopy(product["rating"]),
                "detail": copy.deepcopy(detail),
                "units": copy.deepcopy(option_set["units"]),
                "options": copy.deepcopy(option_set["options"]),
                "date_availability": {
                    "isRequestedDateAvailable": option_set["isRequestedDateAvailable"],
                    "hasAvailableOptions": option_set["hasAvailableOptions"],
                    "availabilityMessage": copy.deepcopy(option_set["availabilityMessage"]),
                },
                "status": assessment["status"],
                "assessment": assessment,
                "source": {
                    "bundle_id": source["bundle_id"],
                    "source_digest": source_digest,
                    "call_ids": [
                        product["search_call_id"],
                        detail["call_id"],
                        option_set["call_id"],
                    ],
                },
            }
        )

    limitations: list[dict[str, Any]] = []
    for index, call in enumerate(source["calls"]):
        if call["status"] == "failure":
            limitations.append(
                {
                    "kind": "mcp_call_failure",
                    "call_id": call["call_id"],
                    "tool": call["tool"],
                    "source_path": f"$.calls[{index}].error",
                }
            )
    missing_gids = [
        product["product_id"]
        for product in search_products
        if product["product_id"] not in details or product["product_id"] not in option_sets
    ]
    if missing_gids:
        limitations.append(
            {
                "kind": "search_results_not_deeply_acquired",
                "product_ids": missing_gids,
                "statement": "검색 결과 중 detail과 날짜 option을 모두 회수하지 않은 상품은 후보가 아니다.",
            }
        )

    canonical_request = {
        "kind": entry["kind"],
        "query": entry["query"],
        "requested_date": requested_date,
        "participant_ids": copy.deepcopy(participant_ids),
        "requested_quantity": len(participant_ids),
    }
    canonical_projection = {
        "canonical_request": canonical_request,
        "candidates": candidates,
        "limitations": limitations,
    }
    result = copy.deepcopy(source)
    result["source_digest"] = source_digest
    result["canonical_request"] = canonical_request
    result["candidates"] = candidates
    result["limitations"] = limitations
    result["canonical_digest"] = canonical_digest(canonical_projection)
    return result


def validate_acquisition_bundle(value: Any) -> dict[str, Any]:
    """Validate structure and all raw product/gid/date relationships.

    The return value is an unaliased copy of the caller's bundle, not the
    canonical projection.  Derived fields are ignored for trust purposes and
    replayed during validation, so a tampered cached candidate cannot make an
    invalid raw receipt valid.
    """

    data = _validate_acquisition_structure(value)
    build_canonical_acquisition(data)
    return data


def _selection(value: Any) -> dict[str, Any]:
    selection = copy.deepcopy(_dict(value, "$"))
    _require_selection_version(selection.get("selection_schema_version"))
    _string(selection.get("selection_id"), "$.selection_id")
    _iso_datetime(selection.get("selected_at"), "$.selected_at")
    _id(selection.get("product_id"), "$.product_id")
    _string(selection.get("option_id"), "$.option_id")
    participant_ids = _unique_strings(selection.get("participant_ids"), "$.participant_ids")
    if not participant_ids:
        raise ContractError("must contain at least one participant", "$.participant_ids")
    quantity = _integer(selection.get("quantity"), "$.quantity", minimum=1)
    if quantity != len(participant_ids):
        raise ContractError("must equal the number of participant_ids", "$.quantity")
    _dict(selection.get("review_input"), "$.review_input")
    return selection


def compile_selected_review_input(
    bundle_value: Any,
    selection_value: Any,
    *,
    bundle_reference: str | None = None,
) -> dict[str, Any]:
    """Compile one validated candidate/option into review schema 1.1 input."""

    bundle = build_canonical_acquisition(bundle_value)
    selection = _selection(selection_value)
    product_id = selection["product_id"]
    candidate = next(
        (item for item in bundle["candidates"] if item["product_id"] == product_id),
        None,
    )
    if candidate is None:
        raise ContractError("must identify a candidate in the acquisition bundle", "$.product_id")
    if candidate["assessment"]["status"] != "reviewable":
        raise ContractError("selected candidate is unavailable", "$.product_id")

    option = next(
        (item for item in candidate["options"] if item["id"] == selection["option_id"]),
        None,
    )
    if option is None:
        raise ContractError("must identify an option in the selected candidate", "$.option_id")
    if selection["quantity"] < option["minPurchaseQuantity"]:
        raise ContractError(
            "must meet the selected option minPurchaseQuantity",
            "$.quantity",
        )
    if not option["selection_eligibility"]["reported_quantity_is_nonzero"]:
        raise ContractError(
            "selected option reports no purchasable quantity",
            "$.option_id",
        )
    if option["selection_eligibility"]["participant_category_match"] is False:
        raise ContractError(
            "selected option conflicts with declared participant categories",
            "$.option_id",
        )

    entry_participant_ids = bundle["canonical_request"]["participant_ids"]
    if selection["participant_ids"] != entry_participant_ids:
        raise ContractError(
            "must exactly match acquisition entry participant_ids",
            "$.participant_ids",
        )

    scope = {
        "product_id": product_id,
        "date": candidate["requested_date"],
        "participant_ids": copy.deepcopy(selection["participant_ids"]),
        "option": option["name"],
    }
    review_input = copy.deepcopy(selection["review_input"])
    review_input["scope"] = copy.deepcopy(scope)
    for collection_name in ("conditions", "questions"):
        collection = review_input.get(collection_name)
        if not isinstance(collection, list):
            # Keep the existing review validator's public error vocabulary.
            continue
        for index, item in enumerate(collection):
            if not isinstance(item, dict):
                raise ContractError(
                    "must be an object before scope binding",
                    f"$.review_input.{collection_name}[{index}]",
                )
            item["scope"] = copy.deepcopy(scope)

    excerpts = copy.deepcopy(candidate["detail"]["excerpts"])
    if not excerpts:
        excerpts = [
            {
                "text": candidate["title"],
                "source_path": "search_widget.title",
                "completeness": "search_title_only",
                "may_support_complete_policy": False,
            }
        ]
    acquisition_provenance = {
        "source_kind": "myrealtrip_mcp_acquisition_bundle",
        "acquisition_schema_version": ACQUISITION_SCHEMA_VERSION,
        "bundle_id": bundle["bundle_id"],
        "source_digest": bundle["source_digest"],
        "canonical_digest": bundle["canonical_digest"],
        "candidate_id": candidate["candidate_id"],
        "product_id": product_id,
        "option_id": option["id"],
        "call_ids": copy.deepcopy(candidate["source"]["call_ids"]),
        "entry": copy.deepcopy(bundle["entry"]),
        "limitations": copy.deepcopy(candidate["assessment"]["needs_check"]),
    }
    if bundle_reference is not None:
        acquisition_provenance["bundle_reference"] = _string(
            bundle_reference,
            "$.bundle_reference",
        )
    review_input["product_snapshot"] = {
        "product_id": product_id,
        "title": candidate["title"],
        "snapshot": {
            "source_url": candidate["canonical_url"],
            "accessed_at": candidate["checked_at"],
            "source_reference": (
                f"acquisition:{bundle['bundle_id']}:candidate:{candidate['candidate_id']}"
            ),
            "excerpts": excerpts,
        },
        "provenance": copy.deepcopy(acquisition_provenance),
    }
    review_input["acquisition_provenance"] = copy.deepcopy(acquisition_provenance)
    review_input["selection_provenance"] = {
        "selection_schema_version": SELECTION_SCHEMA_VERSION,
        "selection_id": selection["selection_id"],
        "selected_at": selection["selected_at"],
        "participant_ids": copy.deepcopy(selection["participant_ids"]),
        "quantity": selection["quantity"],
        "selected_product_id": product_id,
        "selected_option_id": option["id"],
        "selected_option_name": option["name"],
    }
    unit_price = option["unit_price"]
    review_input["price_estimate"] = {
        "kind": "option_unit_price_times_quantity_estimate",
        "unit_price": copy.deepcopy(unit_price),
        "quantity": selection["quantity"],
        "estimated_amount": unit_price["amount"] * selection["quantity"],
        "currency": unit_price["currency"],
        "is_checkout_total": False,
        "limitation": "단순 수량 계산이며 checkout 최종 총액이 아니다.",
        "search_starting_price": copy.deepcopy(candidate["starting_price"]),
    }
    return validate_start_input(review_input)


__all__ = [
    "ACQUISITION_SCHEMA_VERSION",
    "build_canonical_acquisition",
    "compile_selected_review_input",
    "validate_acquisition_bundle",
]
