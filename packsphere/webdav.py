"""Restricted WebDAV browsing, never a writable repository endpoint."""

import base64
import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from xml.etree.ElementTree import Element, SubElement, tostring

from fastapi import Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import select
from .db import Artifact, DavCredential, Membership, Tenant, User
from .usage_metering import record as meter_usage

NS = "DAV:"
READ = ("GET", "HEAD", "PROPFIND", "OPTIONS")
BLOCKED = ("PUT", "POST", "PATCH", "DELETE", "MKCOL", "COPY", "MOVE", "LOCK", "UNLOCK", "PROPPATCH")


def install_dav(app, session_factory, storage_root, artifact_store, public_base_url):
    def authorize(header):
        challenge = {"WWW-Authenticate": 'Basic realm="PackSphere WebDAV"'}
        if not header:
            raise HTTPException(401, "WebDAV token required", headers=challenge)
        raw = None
        username = None
        try:
            scheme, value = header.split(" ", 1)
            if scheme.lower() == "basic":
                plain = base64.b64decode(value, validate=True).decode("utf-8")
                username, raw = plain.split(":", 1)
            elif scheme.lower() == "bearer":
                raw = value
        except (ValueError, UnicodeError):
            pass
        if not raw or not raw.startswith("psdav_"):
            raise HTTPException(401, "Invalid WebDAV credentials", headers=challenge)
        with session_factory() as db:
            item = db.scalar(
                select(DavCredential).where(DavCredential.digest == hashlib.sha256(raw.encode()).hexdigest())
            )
            if not item or item.revoked:
                raise HTTPException(401, "Invalid WebDAV credentials", headers=challenge)
            expires = item.expires_at
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            if expires <= datetime.now(timezone.utc):
                raise HTTPException(401, "Expired WebDAV token", headers=challenge)
            user = db.get(User, item.user_id)
            if not user or (username is not None and username != user.username):
                raise HTTPException(401, "Invalid WebDAV credentials", headers=challenge)
            allowed = json.loads(item.tenants)
            projects = json.loads(item.projects)
            if not user.is_admin:
                current = set(
                    db.scalars(
                        select(Tenant.slug)
                        .join(Membership, Membership.tenant_id == Tenant.id)
                        .where(Membership.user_id == user.id)
                    )
                )
                allowed = [s for s in allowed if s in current]
            return allowed, projects

    def listing(parts, tenants, projects):
        if not parts:
            return [(s, True, None) for s in tenants]
        slug = parts[0]
        if slug not in tenants:
            raise HTTPException(404, "Not found")
        with session_factory() as db:
            tenant = db.scalar(select(Tenant).where(Tenant.slug == slug))
            if not tenant:
                raise HTTPException(404, "Not found")
            if len(parts) == 1:
                return [("files", True, None), ("repositories", True, None)]
            if parts[1] == "files":
                if len(parts) == 2:
                    return [
                        (a.name, False, a.size)
                        for a in db.scalars(
                            select(Artifact).where(Artifact.tenant_id == tenant.id).order_by(Artifact.name).limit(1001)
                        )
                    ]
                name = parts[2] if len(parts) == 3 else None
                a = (
                    db.scalar(select(Artifact).where(Artifact.tenant_id == tenant.id, Artifact.name == name))
                    if name
                    else None
                )
                if not a:
                    raise HTTPException(404, "Not found")
                return None
            if parts[1] != "repositories":
                raise HTTPException(404, "Not found")
            base = storage_root / "repositories" / str(tenant.id)
            # Repository storage path mirrors existing repository publisher layout.
            if len(parts) > 2 and projects and parts[2] not in projects:
                raise HTTPException(404, "Not found")
            sub = parts[2:]
            if any(v in ("", ".", "..") or "/" in v or "\\" in v for v in sub):
                raise HTTPException(404, "Not found")
            target = base.joinpath(*sub)
            if not target.is_relative_to(base) or any(
                x.is_symlink() for x in (base, *[base.joinpath(*sub[:i]) for i in range(1, len(sub) + 1)])
            ):
                raise HTTPException(404, "Not found")
            if not target.exists() and not sub:
                return []
            if not target.exists():
                raise HTTPException(404, "Not found")
            if target.is_file():
                return None
            entries = []
            for child in sorted(target.iterdir(), key=lambda p: p.name):
                if child.is_symlink() or child.name.startswith(".") or child.name in ("_lock",):
                    continue
                if not sub and projects and child.name not in projects:
                    continue
                entries.append((child.name, child.is_dir(), child.stat().st_size if child.is_file() else None))
                if len(entries) > 1000:
                    raise HTTPException(507, "Too many entries")
            return entries

    def locate(parts, tenants, projects):
        listing(parts, tenants, projects)
        if len(parts) < 3:
            raise HTTPException(404, "Not a file")
        with session_factory() as db:
            tenant = db.scalar(select(Tenant).where(Tenant.slug == parts[0]))
            if parts[1] == "files" and len(parts) == 3:
                a = db.scalar(select(Artifact).where(Artifact.tenant_id == tenant.id, Artifact.name == parts[2]))
                if not a:
                    raise HTTPException(404, "Not found")
                return ("artifact", tenant.id, a.sha256, a.size)
            if parts[1] == "repositories":
                base = storage_root / "repositories" / str(tenant.id)
                target = base.joinpath(*parts[2:])
                if target.is_file() and not any(
                    x.is_symlink()
                    for x in (base, *[base.joinpath(*parts[2:][:i]) for i in range(1, len(parts[2:]) + 1)])
                ):
                    return ("file", target, None, target.stat().st_size)
        raise HTTPException(404, "Not a file")

    async def handle(request: Request, path: str = "", authorization: str | None = Header(None)):
        if request.method in BLOCKED:
            return Response(status_code=405, headers={"Allow": ", ".join(READ)})
        tenants, projects = authorize(authorization)
        parts = [p for p in path.strip("/").split("/") if p]
        if any(p in (".", "..") or "\\" in p or "\x00" in p for p in parts):
            raise HTTPException(404, "Not found")
        if request.method == "OPTIONS":
            return Response(headers={"DAV": "1", "Allow": ", ".join(READ), "MS-Author-Via": "DAV"})
        entries = listing(parts, tenants, projects)
        if request.method == "PROPFIND":
            depth = request.headers.get("depth", "1")
            if depth not in ("0", "1"):
                raise HTTPException(400, "Only Depth 0 or 1 supported")
            root = Element("{DAV:}multistatus")

            def record(pieces, directory, size=None):
                r = SubElement(root, "{DAV:}response")
                href = "/dav/" + "/".join(quote(v, safe="") for v in pieces)
                SubElement(r, "{DAV:}href").text = href + ("/" if directory and not href.endswith("/") else "")
                ps = SubElement(r, "{DAV:}propstat")
                prop = SubElement(ps, "{DAV:}prop")
                SubElement(prop, "{DAV:}displayname").text = pieces[-1] if pieces else "PackSphere"
                ty = SubElement(prop, "{DAV:}resourcetype")
                if directory:
                    SubElement(ty, "{DAV:}collection")
                if size is not None:
                    SubElement(prop, "{DAV:}getcontentlength").text = str(size)
                SubElement(ps, "{DAV:}status").text = "HTTP/1.1 200 OK"

            current_size = None
            if entries is None:
                current_size = locate(parts, tenants, projects)[3]
            record(parts, entries is not None, current_size)
            if depth == "1" and entries is not None:
                if len(entries) > 1000:
                    raise HTTPException(507, "Too many entries")
                for name, is_dir, size in entries:
                    record(parts + [name], is_dir, size)
            return Response(
                content=b'<?xml version="1.0" encoding="utf-8"?>' + tostring(root, encoding="utf-8"),
                status_code=207,
                media_type="application/xml",
            )
        if entries is not None:
            raise HTTPException(405, "Use PROPFIND for directory listing")
        kind, ref, digest, _size = locate(parts, tenants, projects)
        with session_factory() as db:
            tenant = db.scalar(select(Tenant).where(Tenant.slug == parts[0]))
            tenant_id = tenant.id
        raw_range = request.headers.get("range")
        first, last = 0, _size - 1
        if raw_range:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", raw_range.strip())
            if not match or not any(match.groups()):
                raise HTTPException(416, "Invalid byte range", headers={"Content-Range": f"bytes */{_size}"})
            left, right = match.groups()
            if left:
                first = int(left)
                last = min(int(right), _size - 1) if right else _size - 1
                if first >= _size or last < first:
                    raise HTTPException(416, "Unsatisfiable byte range", headers={"Content-Range": f"bytes */{_size}"})
            else:
                suffix = int(right)
                if suffix == 0 or _size == 0:
                    raise HTTPException(416, "Unsatisfiable byte range", headers={"Content-Range": f"bytes */{_size}"})
                first = max(0, _size - suffix)
        length = max(0, last - first + 1)
        headers = {"Accept-Ranges": "bytes", "Content-Length": str(length)}
        if raw_range:
            headers["Content-Range"] = f"bytes {first}-{last}/{_size}"
        status = 206 if raw_range else 200
        if request.method == "HEAD":
            return Response(status_code=status, headers=headers, media_type="application/octet-stream")
        transfer_key = "dav-download:" + uuid.uuid4().hex

        def chunks():
            transferred = 0
            from contextlib import nullcontext

            source_context = artifact_store.materialize(ref, digest) if kind == "artifact" else nullcontext(ref)
            with source_context as source:
                with source.open("rb") as stream:
                    stream.seek(first)
                    remaining = length
                    try:
                        while remaining:
                            data = stream.read(min(1024 * 1024, remaining))
                            if not data:
                                break
                            remaining -= len(data)
                            transferred += len(data)
                            yield data
                    finally:
                        if transferred:
                            with session_factory.begin() as db:
                                meter_usage(db, tenant_id, transfer_key, "download_bytes", transferred)

        return StreamingResponse(chunks(), status_code=status, headers=headers, media_type="application/octet-stream")

    app.add_api_route("/dav", handle, methods=list(READ) + list(BLOCKED))
    app.add_api_route("/dav/{path:path}", handle, methods=list(READ) + list(BLOCKED))
