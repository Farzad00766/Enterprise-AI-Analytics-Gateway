"""Function ACL equivalence only; raw captures and all non-ACL attributes remain unchanged."""

import hashlib
import json
import re


def fail():
    raise ValueError("unsupported-function-acl")


def identifier(text, start, delimiter):
    if "\x00" in text:
        fail()
    if start < len(text) and text[start] == '"':
        value = ""
        index = start + 1
        while index < len(text):
            char = text[index]
            if char == '"':
                if index + 1 < len(text) and text[index + 1] == '"':
                    value += '"'
                    index += 2
                    continue
                if not value:
                    fail()
                return value, index + 1
            value += char
            index += 1
        fail()
    end = text.find(delimiter, start) if delimiter else len(text)
    if end < start:
        fail()
    value = text[start:end]
    if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9$]*", value):
        fail()
    return value, end


def array_items(value):
    if type(value) is not str or not value.startswith("{") or not value.endswith("}"):
        fail()
    index, end, items = 1, len(value) - 1, []
    while index < end:
        item = ""
        quoted = value[index] == '"'
        if quoted:
            index += 1
        closed = not quoted
        while index < end:
            char = value[index]
            if char == "\\":
                index += 1
                if index >= end:
                    fail()
                item += value[index]
            elif quoted and char == '"':
                index += 1
                closed = True
                break
            elif not quoted and char == ",":
                break
            elif not quoted and char in '{}" \t\r\n':
                fail()
            else:
                item += char
            index += 1
        if not closed or not item or (not quoted and item.upper() == "NULL"):
            fail()
        items.append(item)
        if index < end:
            if value[index] != "," or index + 1 == end:
                fail()
            index += 1
    return items


def acl_entries(value):
    if value is None:
        return None
    entries = []
    for item in array_items(value):
        if item.startswith("="):
            grantee, index = ("public", ""), 0
        else:
            name, index = identifier(item, 0, "=")
            grantee = ("role", name)
        if index >= len(item) or item[index] != "=":
            fail()
        index += 1
        slash = item.find("/", index)
        if slash < 0:
            fail()
        privilege = item[index:slash]
        if privilege not in {"", "X", "X*"}:
            fail()
        grantor, end = identifier(item, slash + 1, None)
        if end != len(item):
            fail()
        entries.append((*grantee, privilege, grantor))
    return entries


def function_rows(rows, *, remove_lock_writer=False):
    result = []
    for original in rows:
        if len(original) != 8:
            fail()
        row = original[:]
        entries = acl_entries(row[7])
        if remove_lock_writer and row[:2] == ["audit", "integrity_lock"]:
            entry = ("role", "eaag_s06_audit_writer", "X", "eaag_s06_audit_delivery")
            if entries is None or entries.count(entry) != 1:
                raise ValueError("reviewed-acl-entry-missing-or-duplicate")
            entries.remove(entry)
        row[7] = ("null",) if entries is None else ("acl", tuple(sorted(entries)))
        result.append(row)
    return result


def projection(value, *, remove_lock_writer=False):
    result = dict(value)
    result["functions"] = function_rows(value["functions"], remove_lock_writer=remove_lock_writer)
    return result


def security_equivalent(left, right):
    # Validate raw integrity stamps independently; do not canonicalize a historical hash.
    for value in (left, right):
        raw = json.dumps(value["projection"], sort_keys=True, default=str).encode()
        if hashlib.sha256(raw).hexdigest() != value["boundarySha256"]:
            raise ValueError("raw-security-projection-hash-drift")
    return projection(left["projection"]) == projection(right["projection"]) and {
        k: v for k, v in left.items() if k not in {"projection", "boundarySha256"}
    } == {k: v for k, v in right.items() if k not in {"projection", "boundarySha256"}}
