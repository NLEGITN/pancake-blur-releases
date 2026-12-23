"""The app's name, read from static/brand.js (the single place to change it)."""
import json
import os
import re

_HERE = os.path.dirname(os.path.abspath(__file__))


def _load():
    try:
        with open(os.path.join(_HERE, "static", "brand.js"), encoding="utf-8") as f:
            src = f.read()
        m = re.search(r"window\.BRAND\s*=\s*(\{.*?\});", src, re.S)
        return json.loads(m.group(1))
    except Exception:
        return {"name": "Pancake Blur", "id": "PancakeBlur", "tagline": "", "lookName": "", "oldNames": [], "oldIds": []}


BRAND = _load()
NAME = BRAND["name"]
ID = BRAND["id"]
TAGLINE = BRAND.get("tagline", "")
LOOK = BRAND.get("lookName", NAME.upper())
OLD_NAMES = BRAND.get("oldNames", [])
OLD_IDS = BRAND.get("oldIds", [])
VERSION = BRAND.get("version", "")
UA = re.sub(r"[^A-Za-z0-9]+", "-", NAME).strip("-") or "app"
