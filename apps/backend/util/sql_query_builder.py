"""SQLAlchemy query-builder — the Postgres replacement for ``mongo_query_builder``.

Phase 5 of the Mongo→Postgres migration. It translates the same request DTO
(and the same ``filters`` list) the Mongo services consumed into SQLAlchemy
WHERE expressions, so the ported services keep their public behaviour while
the underlying store changes.

Operator mapping (Mongo → SQL):

====================  ==============================  =======================
Mongo operator        SQL equivalent                   Notes
====================  ==============================  =======================
``$regex .*x.*``      ``col ILIKE '%x%'``             substring, case-insens.
``$regex \\bword\\b`` ``col ~* '\\mword\\M'``         Postgres word boundary
``$in``               ``col IN (...)``
``$in`` (JSONB array) ``col ?| array[...]``           "contains any of"
``$ne``               ``col != ...``                  (``!`` prefix)
``$gte`` / ``$lte``   ``col >= ...`` / ``col <= ...``
``$exists``           ``col IS NOT NULL``
``$all`` (JSONB)      ``col @> array[...]``           "contains all of"
``$expr/$toDate``     ``col >= to_date(...)``         special case (see below)
====================  ==============================  =======================

Special cases without a 1:1 mapping (documented, not silently guessed):

* ``$regex \\bword\\b`` — Mongo's ``\\b`` is ASCII-word-aware; PostgreSQL's
  ``\\m``/``\\M`` are close but not identical for Unicode. Acceptable for the
  current latin/identifier fields.
* ``$expr { $toDate: "$field" }`` — Mongo casts a *string* column to date on
  the fly. Our Postgres schema stores dates as ``TIMESTAMPTZ`` or epoch
  ``BIGINT``, never strings, so this branch is resolved by column type and is
  documented as a legacy compatibility path.
* ``searchIgnoreSpecial`` — Mongo builds a ``[\\s\\W_]*`` regex; PostgreSQL
  regex supports ``\\s``/``\\W`` but Python's ``re.escape`` output is not
  always portable, so this is mapped best-effort to ``~*``.
"""
from __future__ import annotations

import re
from typing import Any, Optional

import dateparser
from sqlalchemy import BigInteger, DateTime, Text, and_, cast, literal, not_, or_
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.sql.elements import ColumnElement

from util.case import camel_to_snake, to_uuid

DEFAULT_IGNORE = (
    "orderBy,order,page,size,search,search_by,operator,source,startDate,"
    "endDate,filters,timeframe,multiSearch,readWrite"
)


def _col(model, field: str):
    """Resolve a camelCase field name to its ORM column (``id``/``_id`` → PK)."""
    if field in ("id", "_id"):
        return model.id
    return getattr(model, camel_to_snake(field))


def _is_jsonb(col) -> bool:
    return isinstance(col.type, JSONB)


def _word_boundary_regex(col, term: str) -> ColumnElement:
    """``$regex: \\bword\\b`` → ``col ~* '\\mword\\M'`` (Postgres word boundary)."""
    return col.op("~*")(rf"\m{re.escape(term)}\M")


def _ignore_empty_array(dictionary: dict) -> dict:
    """Drop empty-list values (Mongo's ``ignore_empty_array`` behaviour)."""
    return {
        key: value
        for key, value in dictionary.items()
        if not (isinstance(value, list) and not value)
    }


def _parse_date_value(col, value) -> Any:
    """Coerce a gte/lte string to a value comparable with the column type.

    Used only by the legacy ``$expr/$toDate`` path. ``DateTime`` → datetime,
    ``BigInteger`` (epoch) → epoch millis, anything else → raw string
    (documented gap).
    """
    parsed = dateparser.parse(str(value))
    if parsed is None:
        return str(value)
    if isinstance(col.type, DateTime):
        return parsed
    if isinstance(col.type, BigInteger):
        return int(parsed.timestamp() * 1000)
    return str(value)



def build_query(
    model,
    dto,
    text_type: Optional[str] = None,
    multi_field: Optional[dict] = None,
    ignore: str = DEFAULT_IGNORE,
    is_dict: bool = False,
    additional_ignore: Optional[str] = None,
    date_fields: Optional[list] = None,
    ignore_field: Optional[list] = None,
    search_ignore_special: bool = False,
) -> list:
    """Build a list of SQLAlchemy WHERE expressions from a request DTO.

    Mirrors ``mongo_query_builder`` semantics. Returns a list of expressions
    that must be AND-combined (empty list = no filter). Pass the result to
    ``repository.find(where=...)`` / ``repository.count(where=...)``.
    """
    if additional_ignore:
        ignore = f"{ignore},{additional_ignore}"

    if multi_field is None:
        multi_field = {"account_id": "shared"}

    dictionary = dto if is_dict else dto.dict()
    dictionary = _ignore_empty_array(dictionary)

    conditions: list = []

    # id filter → PK equality (Mongo renamed ``id`` → ``_id``).
    id_value = dictionary.pop("id", None)
    if id_value is None:
        id_value = dictionary.pop("_id", None)
    if id_value is not None:
        conditions.append(model.id == to_uuid(id_value))

    # startDate/endDate → created_at range.
    if dictionary.get("startDate") and dictionary.get("endDate"):
        conditions.append(
            _col(model, "createdAt")
            >= dateparser.parse(str(dictionary["startDate"]))
        )
        conditions.append(
            _col(model, "createdAt")
            <= dateparser.parse(str(dictionary["endDate"]))
        )

    # timeframe → range on ``lastActive`` (or an explicit field).
    timeframe = dictionary.get("timeframe")
    if timeframe:
        field = timeframe.get("field") or "lastActive"
        col = _col(model, field)
        conditions.append(col >= timeframe.get("start"))
        conditions.append(col <= timeframe.get("end"))

    # searchIgnoreSpecial — best-effort regex (see module docstring).
    search = dictionary.get("search")
    if search_ignore_special and search:
        search = r"[\s\W_]*".join(map(re.escape, search.split()))
        dictionary["search"] = search

    # search_by + search (+ operator and/or).
    search_by = dictionary.get("search_by")
    if search_by and search:
        conditions.append(
            _build_search(model, search_by, search, dictionary.get("operator"))
        )

    # multiSearch (word-boundary regex across fields).
    multi_search = dictionary.get("multiSearch")
    if search_by and multi_search:
        conditions.append(_build_multi_search(model, search_by, multi_search))

    # filters — the advanced query DSL.
    filters = dictionary.get("filters")
    if isinstance(filters, list):
        conditions.extend(build_filter_conditions(model, filters, date_fields))

    # direct field loop.
    ignore_set = set(ignore.split(","))
    text_fields = set((text_type or "").split(","))
    for key, value in dictionary.items():
        if isinstance(value, bool):
            continue  # Mongo skipped bools in the direct loop.
        if value is None or key in ignore_set:
            continue
        col = _col(model, key)
        if text_type and key in text_fields:
            conditions.append(col.ilike(f"%{value}%"))
        elif key in multi_field:
            conditions.append(
                or_(col == value, _col(model, multi_field[key]) == value)
            )
        elif isinstance(value, list):
            if _is_jsonb(col):
                # ``$in`` on a JSONB array → ``?|`` (contains any). The right
                # side must be ``text[]``, not JSONB — hence the explicit cast.
                conditions.append(
                    col.op("?|")(cast(literal(value), ARRAY(Text())))
                )
            else:
                conditions.append(col.in_(value))
        elif isinstance(value, str) and "!" in value:
            conditions.append(col != value.replace("!", ""))
        else:
            if ignore_field and key in ignore_field:
                continue
            conditions.append(col == value)

    return conditions



def _build_search(model, search_by, search: str, operator: Optional[str]):
    """``search_by`` + ``search`` (+ ``operator``) → ``OR(field conditions)``."""
    exprs = []
    for field in search_by:
        col = _col(model, field)
        if operator:
            term_exprs = [
                _word_boundary_regex(col, term) for term in search.split(" ")
            ]
            if operator == "and":
                exprs.append(and_(*term_exprs))
            else:
                exprs.append(or_(*term_exprs))
        else:
            exprs.append(col.ilike(f"%{search}%"))
    return or_(*exprs)


def _build_multi_search(model, search_by, multi_search: list):
    """``multiSearch`` → word-boundary regex across fields, all OR-ed."""
    exprs = []
    for field in search_by:
        col = _col(model, field)
        term_exprs = [
            _word_boundary_regex(col, term) for term in multi_search
        ]
        exprs.append(or_(*term_exprs))
    return or_(*exprs)


def build_filter_conditions(model, filters: list, date_fields: Optional[list] = None) -> list:
    """Translate the advanced ``filters`` DSL into SQLAlchemy expressions.

    Mirrors ``mongo_filter_query_builder``: each filter becomes an expression
    grouped into ``and`` / ``or`` / ``nor`` (Mongo ``$and``/``$or``/``$nor``).
    Returns a list of expressions to be AND-combined at the caller.
    """
    and_list: list = []
    or_list: list = []
    nor_list: list = []

    for f in filters:
        expr = _build_one_filter(model, f, date_fields)
        if expr is None:
            continue
        if "not" in (f.get("operator") or ""):
            nor_list.append(expr)
        elif f.get("operator_type", "and") == "or":
            or_list.append(expr)
        else:
            and_list.append(expr)

    result: list = []
    if and_list:
        result.append(and_(*and_list))
    if or_list:
        result.append(or_(*or_list))
    if nor_list:
        result.append(not_(or_(*nor_list)))
    return result


def _build_one_filter(model, f: dict, date_fields: Optional[list]):
    """Translate a single advanced filter dict into one expression (or None)."""
    field = f.get("field")
    if not field:
        return None
    col = _col(model, field)
    operator = f.get("operator")
    value = f.get("value") or {}

    if date_fields and field in date_fields:
        if value.get("gte"):
            value["gte"] = dateparser.parse(str(value["gte"]))
        if value.get("lte"):
            value["lte"] = dateparser.parse(str(value["lte"]))

    if operator in ("is", "is not"):
        is_val = value.get("is")
        if is_val is None:
            return None
        # Legacy $expr/$toDate path: empty ``is`` + gte/lte on a date-ish field.
        if is_val == "" and (value.get("gte") or value.get("lte")):
            return _build_date_expr(col, value)
        return col == is_val
    elif operator in ("is one of", "is not one of"):
        vals = value.get("isOneOf")
        if not vals:
            return None
        return col.in_(vals)
    elif operator == "greater than equals":
        if value.get("gte") is None:
            return None
        return col >= value["gte"]
    elif operator == "less than equals":
        if value.get("lte") is None:
            return None
        return col <= value["lte"]
    elif operator in ("is between", "is not between"):
        gte, lte = value.get("gte"), value.get("lte")
        if gte is None or lte is None:
            return None
        return col.between(gte, lte)
    elif operator in ("is exist", "is not exist"):
        return col.isnot(None)
    elif operator in ("is contains", "is not contains"):
        if not value.get("is"):
            return None
        return _word_boundary_regex(col, value["is"])
    elif operator == "all":
        vals = value.get("isOneOf")
        if not vals:
            return None
        return col.contains(vals)
    return None


def _build_date_expr(col, value: dict):
    """Legacy ``$expr/$toDate``: ``is == ""`` with gte/lte on a date field."""
    conditions = []
    if value.get("gte"):
        conditions.append(col >= _parse_date_value(col, value["gte"]))
    if value.get("lte"):
        conditions.append(col <= _parse_date_value(col, value["lte"]))
    return and_(*conditions) if conditions else None
