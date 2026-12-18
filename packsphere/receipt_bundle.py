"""Portable tenant receipt-ledger archives; administrative, never bank/fiscal proof."""

import hashlib
import hmac
import os
from pathlib import Path
from . import audit_bundle
from .billing_receipt_ledger import page, verify_page

MAX_PAGES = 100000
MAX_PAGE_BYTES = 8 * 1024 * 1024


def _key(key):
    if key is not None and (not isinstance(key, bytes) or not 32 <= len(key) <= 4096):
        raise ValueError("Invalid receipt bundle HMAC key")


def export(db, destination, *, tenant_id, page_size=100, key=None):
    _key(key)
    if type(tenant_id) is not int or tenant_id < 1 or type(page_size) is not int or not 1 <= page_size <= 500:
        raise ValueError("Invalid receipt bundle options")
    folder = Path(destination)
    folder.mkdir(mode=0o700)
    descriptors, totals, count, cursor, watermark = [], {}, 0, 0, None
    try:
        for index in range(MAX_PAGES):
            document = page(db, tenant_id, after_id=cursor, through_id=watermark, limit=page_size)
            verify_page(document)
            watermark = document["through_id"]
            raw = audit_bundle._encode(document)
            if len(raw) > MAX_PAGE_BYTES:
                raise ValueError("Receipt bundle page exceeds maximum size")
            name = f"page-{index:08d}.json"
            audit_bundle._save(folder / name, raw)
            descriptors.append({"name": name, "sha256": hashlib.sha256(raw).hexdigest(), "count": document["count"]})
            count += document["count"]
            for currency, value in document["totals_by_currency"].items():
                totals[currency] = totals.get(currency, 0) + value
            if document["next_after_id"] is None:
                break
            cursor = document["next_after_id"]
        else:
            raise ValueError("Receipt bundle page limit exceeded")
        manifest = {
            "schema": "packsphere.billing.receipt-bundle.v1",
            "tenant_id": tenant_id,
            "through_id": watermark,
            "count": count,
            "totals_by_currency": dict(sorted(totals.items())),
            "pages": descriptors,
            "verified_payment": False,
            "non_fiscal": True,
        }
        if key is not None:
            manifest["hmac_sha256"] = hmac.new(key, audit_bundle._encode(manifest), hashlib.sha256).hexdigest()
        audit_bundle._save(folder / "manifest.json", audit_bundle._encode(manifest))
        return {"output": str(folder), "count": count, "pages": len(descriptors), "through_id": watermark}
    except BaseException:
        for child in folder.iterdir():
            if child.is_file() or child.is_symlink():
                child.unlink()
        folder.rmdir()
        raise


def verify(directory, *, key=None, require_authentication=False):
    _key(key)
    fd = os.open(directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        manifest = audit_bundle._decode(audit_bundle._read(fd, "manifest.json", MAX_PAGE_BYTES))
        if not isinstance(manifest, dict):
            raise ValueError("Invalid receipt bundle manifest")
        signed = "hmac_sha256" in manifest
        fields = {
            "schema",
            "tenant_id",
            "through_id",
            "count",
            "totals_by_currency",
            "pages",
            "verified_payment",
            "non_fiscal",
        }
        if set(manifest) != fields | ({"hmac_sha256"} if signed else set()):
            raise ValueError("Unexpected receipt bundle manifest fields")
        if (
            manifest["schema"] != "packsphere.billing.receipt-bundle.v1"
            or manifest["verified_payment"] is not False
            or manifest["non_fiscal"] is not True
        ):
            raise ValueError("Invalid receipt bundle schema")
        if require_authentication and not signed:
            raise ValueError("Authenticated receipt bundle required")
        if signed:
            unsigned = {k: v for k, v in manifest.items() if k != "hmac_sha256"}
            signature = manifest["hmac_sha256"]
            if (
                key is None
                or not isinstance(signature, str)
                or not hmac.compare_digest(
                    hmac.new(key, audit_bundle._encode(unsigned), hashlib.sha256).hexdigest(), signature
                )
            ):
                raise ValueError("Receipt bundle HMAC mismatch")
        if (
            type(manifest["tenant_id"]) is not int
            or manifest["tenant_id"] < 1
            or type(manifest["through_id"]) is not int
            or manifest["through_id"] < 0
            or type(manifest["count"]) is not int
            or manifest["count"] < 0
            or not isinstance(manifest["pages"], list)
            or not 1 <= len(manifest["pages"]) <= MAX_PAGES
        ):
            raise ValueError("Invalid receipt bundle metadata")
        totals, count, cursor, expected = {}, 0, 0, {"manifest.json"}
        for index, descriptor in enumerate(manifest["pages"]):
            name = f"page-{index:08d}.json"
            if (
                not isinstance(descriptor, dict)
                or set(descriptor) != {"name", "sha256", "count"}
                or descriptor["name"] != name
            ):
                raise ValueError("Invalid receipt bundle page description")
            if type(descriptor["count"]) is not int or descriptor["count"] < 0:
                raise ValueError("Invalid receipt bundle page count")
            raw = audit_bundle._read(fd, name, MAX_PAGE_BYTES)
            if not isinstance(descriptor["sha256"], str) or not hmac.compare_digest(
                hashlib.sha256(raw).hexdigest(), descriptor["sha256"]
            ):
                raise ValueError("Receipt bundle page digest mismatch")
            doc = audit_bundle._decode(raw)
            verify_page(doc)
            if (
                doc["tenant_id"] != manifest["tenant_id"]
                or doc["through_id"] != manifest["through_id"]
                or doc["after_id"] != cursor
                or descriptor["count"] != doc["count"]
            ):
                raise ValueError("Receipt bundle page discontinuity")
            count += doc["count"]
            for currency, amount in doc["totals_by_currency"].items():
                totals[currency] = totals.get(currency, 0) + amount
            expected.add(name)
            if index + 1 < len(manifest["pages"]):
                if doc["next_after_id"] is None:
                    raise ValueError("Receipt bundle trailing pages")
                cursor = doc["next_after_id"]
            elif doc["next_after_id"] is not None:
                raise ValueError("Receipt bundle incomplete")
        if count != manifest["count"] or dict(sorted(totals.items())) != manifest["totals_by_currency"]:
            raise ValueError("Receipt bundle totals mismatch")
        if set(os.listdir(fd)) != expected:
            raise ValueError("Unexpected receipt bundle member")
        return {
            "verified": True,
            "authenticated": signed,
            "count": count,
            "pages": len(manifest["pages"]),
            "tenant_id": manifest["tenant_id"],
            "through_id": manifest["through_id"],
            "totals_by_currency": manifest["totals_by_currency"],
        }
    finally:
        os.close(fd)
