"""Restricted WebDAV browsing, never a writable repository endpoint."""

import base64
import hashlib
import json
import re
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import quote
from xml.etree.ElementTree import Element, SubElement, tostring

from fastapi import Header, HTTPException, Request, Response
from sqlalchemy import select
from .db import Artifact, DavCredential, Membership, Tenant, User, RetiredTenant, SFTPMount
from .accounts import enabled
from .download_metering import download_response, ledger_meter

NS = "DAV:"
READ = ("GET", "HEAD", "PROPFIND", "OPTIONS")
BLOCKED = ("PUT", "POST", "PATCH", "DELETE", "MKCOL", "COPY", "MOVE", "LOCK", "UNLOCK", "PROPPATCH")


def oci_directory(storage_root, tenant_id, sub, projects):
    """Expose the published OCI tree without staging files or housekeeping state."""
    root = storage_root / "oci"
    base = root / str(tenant_id)
    if root.is_symlink() or base.is_symlink():
        raise HTTPException(404, "Not found")

    def valid(path):
        if not path:
            return True
        project, *relative = path
        if projects and project not in projects:
            return False
        if not re.fullmatch(r"[a-z0-9]+(?:[._-][a-z0-9]+)*", project):
            return False
        if not relative:
            return True
        family = relative[0]
        if family == "tags":
            return len(relative) == 1 or (
                len(relative) == 2 and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", relative[1])
            )
        if family in {"manifests", "blobs"}:
            return len(relative) == 1 or (
                relative[1] == "sha256"
                and (len(relative) == 2 or (len(relative) == 3 and re.fullmatch(r"[a-f0-9]{64}", relative[2])))
            )
        return False

    def leaf(path):
        return len(path) == 4 or (len(path) == 3 and path[1] == "tags")

    if not valid(sub) or any(base.joinpath(*sub[:i]).is_symlink() for i in range(1, len(sub) + 1)):
        raise HTTPException(404, "Not found")
    folder = base.joinpath(*sub)
    if leaf(sub) and folder.is_file():
        return None
    if not sub and not base.exists():
        return []
    if not folder.is_dir() or leaf(sub):
        raise HTTPException(404, "Not found")
    rows = []
    for child in folder.iterdir():
        path = [*sub, child.name]
        if child.is_symlink() or not valid(path):
            continue
        if leaf(path) and child.is_file():
            rows.append((child.name, False, child.stat().st_size))
        elif not leaf(path) and child.is_dir():
            rows.append((child.name, True, None))
        if len(rows) > 1000:
            raise HTTPException(507, "Too many entries")
    return sorted(rows)


def mount_namespace(session_factory, storage_root, *, protocol="dav"):
    prefix = {"dav": "psdav_", "sftp": "pssftp_"}[protocol]
    live = ~Tenant.id.in_(select(RetiredTenant.tenant_id))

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
        if not raw or not raw.startswith(prefix):
            raise HTTPException(401, "Invalid WebDAV credentials", headers=challenge)
        with session_factory() as db:
            item = db.scalar(
                select(DavCredential).where(DavCredential.digest == hashlib.sha256(raw.encode()).hexdigest())
            )
            if not item or item.revoked or (db.get(SFTPMount, item.id) is not None) != (protocol == "sftp"):
                raise HTTPException(401, "Invalid WebDAV credentials", headers=challenge)
            expires = item.expires_at
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            if expires <= datetime.now(timezone.utc):
                raise HTTPException(401, "Expired WebDAV token", headers=challenge)
            user = db.get(User, item.user_id)
            if not user or not enabled(db, user.id) or (username is not None and username != user.username):
                raise HTTPException(401, "Invalid WebDAV credentials", headers=challenge)
            allowed = json.loads(item.tenants)
            projects = json.loads(item.projects)
            scope = select(Tenant.slug).where(live, Tenant.slug.in_(allowed))
            if not user.is_admin:
                scope = scope.join(Membership, Membership.tenant_id == Tenant.id).where(Membership.user_id == user.id)
            current = set(db.scalars(scope))
            allowed = [s for s in allowed if s in current]
            return allowed, projects

    def listing(parts, tenants, projects):
        if not parts:
            return [(s, True, None) for s in tenants]
        slug = parts[0]
        if slug not in tenants:
            raise HTTPException(404, "Not found")
        with session_factory() as db:
            tenant = db.scalar(select(Tenant).where(Tenant.slug == slug, live))
            if not tenant:
                raise HTTPException(404, "Not found")
            if len(parts) == 1:
                return [("files", True, None), ("repositories", True, None), ("oci", True, None)]
            if parts[1] == "oci":
                return oci_directory(storage_root, tenant.id, parts[2:], projects)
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
            if base.parent.is_symlink() or any(
                v.startswith(".") or v in ("", "_lock") or "/" in v or "\\" in v for v in sub
            ):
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
        if listing(parts, tenants, projects) is not None:
            raise HTTPException(404, "Not a file")
        if len(parts) < 3:
            raise HTTPException(404, "Not a file")
        with session_factory() as db:
            tenant = db.scalar(select(Tenant).where(Tenant.slug == parts[0], live))
            if not tenant:
                raise HTTPException(404, "Not found")
            if parts[1] == "oci":
                target = storage_root / "oci" / str(tenant.id) / Path(*parts[2:])
                return ("file", target, None, target.stat().st_size)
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

    return authorize, listing, locate


def install_dav(app, session_factory, storage_root, artifact_store, public_base_url):
    authorize, listing, locate = mount_namespace(session_factory, storage_root)
    live = ~Tenant.id.in_(select(RetiredTenant.tenant_id))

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
            tenant = db.scalar(select(Tenant).where(Tenant.slug == parts[0], live))
            if not tenant:
                raise HTTPException(404, "Not found")
            tenant_id = tenant.id

        def source():
            return artifact_store.materialize(ref, digest)

        return download_response(
            request,
            source if kind == "artifact" else ref,
            _size,
            ledger_meter(session_factory, tenant_id, "dav-download"),
        )

    app.add_api_route("/dav", handle, methods=list(READ) + list(BLOCKED))
    app.add_api_route("/dav/{path:path}", handle, methods=list(READ) + list(BLOCKED))
