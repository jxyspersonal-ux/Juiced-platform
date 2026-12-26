"""Normalize documented TERMS callback payloads from JSON, form or raw key:value lines."""
import json
from urllib.parse import parse_qs

def parse_vendor_message(raw: bytes, content_type: str = "") -> dict:
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        raise ValueError("Empty device callback")
    if "json" in content_type.lower() or text.startswith("{"):
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("Callback JSON must be an object")
        return {str(k).upper(): v for k, v in data.items()}
    if "application/x-www-form-urlencoded" in content_type.lower():
        parsed = parse_qs(text, keep_blank_values=True)
        return {str(k).upper(): values[-1] for k, values in parsed.items()}
    # Device protocol examples use semicolon-separated key:value pairs ending CRLF.
    result = {}
    for segment in text.replace("\r", "").replace("\n", "").split(";"):
        if not segment.strip():
            continue
        if ":" not in segment:
            continue
        key, value = segment.split(":", 1)
        result[key.strip().upper()] = value.strip()
    if not result:
        raise ValueError("Unrecognized TERMS callback format")
    return result
