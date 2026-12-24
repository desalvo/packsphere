"""Opt-in challenge exchange with an operator-pinned issuer and read-only scope."""

import base64
import os
import re
import stat
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit

from .http_request import http_request
from .oci_mirror_import import _strict_json_bytes


class PullError(ValueError):
    pass


def read_secret(path):
    if path is None:
        return None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            info = os.fstat(fd)
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or info.st_mode & 0o077
                or not 1 <= info.st_size <= 16384
            ):
                raise PullError("Expected restricted regular secret file")
            raw = os.read(fd, 16385)
            after = os.fstat(fd)
            if len(raw) != info.st_size or info.st_ctime_ns != after.st_ctime_ns:
                raise PullError("Secret changed while reading")
            secret = raw.decode("ascii").rstrip("\r\n")
        finally:
            os.close(fd)
    except (OSError, UnicodeError) as error:
        raise PullError("Unavailable or malformed registry secret") from error
    if not re.fullmatch(r"[!-~]+", secret):
        raise PullError("Invalid registry secret")
    return secret


def validate_auth(token_file, realm, service, basic_file):
    if realm is None and service is None and basic_file is None:
        return
    if token_file is not None or not isinstance(realm, str) or not isinstance(service, str):
        raise PullError("Choose static bearer or pinned negotiation with realm and service")
    try:
        http_request(realm)
        endpoint = urlsplit(realm)
        _ = endpoint.port
    except ValueError:
        raise PullError("Invalid bearer issuer URL") from None
    if (
        "?" in realm
        or "#" in realm
        or '"' in realm
        or not realm.isascii()
        or not endpoint.path.startswith("/")
        or not re.fullmatch(r"[A-Za-z0-9._:-]{1,255}", service)
    ):
        raise PullError("Invalid bearer realm or service")


def _challenge(headers, realm, service, scope):
    challenge = headers.get("WWW-Authenticate", "")
    if hasattr(headers, "get_all") and len(headers.get_all("WWW-Authenticate", [])) != 1:
        raise PullError("Ambiguous registry authentication challenge")
    if len(challenge) > 4096 or challenge[:7].lower() != "bearer ":
        raise PullError("Expected a single Bearer challenge")
    fields = {}
    for pair in challenge[7:].split(","):
        match = re.fullmatch(r' *(realm|service|scope) *= *"([^"\\\x00-\x1f\x7f]+)" *', pair, flags=re.IGNORECASE)
        if not match or match[1].lower() in fields:
            raise PullError("Invalid bearer challenge parameters")
        fields[match[1].lower()] = match[2]
    if fields.get("realm") != realm or fields.get("service") != service or fields.get("scope", scope) != scope:
        raise PullError("Unpinned bearer issuer, service or scope")


class RegistryAuth:
    """Only negotiated pull tokens are cached, for this graph traversal alone."""

    def __init__(self, repo, token_file, realm, service, basic_file):
        validate_auth(token_file, realm, service, basic_file)
        self.token = read_secret(token_file)
        self.realm = realm
        self.service = service
        self.scope = f"repository:{repo}:pull"
        self.basic_file = basic_file

    def open(self, opener, target, headers, timeout):
        def request():
            auth = {"Authorization": "Bearer " + self.token} if self.token else {}
            return opener.open(http_request(target, headers={**headers, **auth}), timeout=timeout)

        try:
            return request()
        except HTTPError as error:
            if error.code != 401 or self.realm is None:
                raise
            with error:
                _challenge(error.headers, self.realm, self.service, self.scope)
        query = urlencode({"service": self.service, "scope": self.scope})
        headers_for_issuer = {"Accept": "application/json"}
        credentials = read_secret(self.basic_file)
        if credentials:
            if not all(credentials.partition(":")):
                raise PullError("Expected username:password in restricted credentials file")
            headers_for_issuer["Authorization"] = "Basic " + base64.b64encode(credentials.encode("ascii")).decode(
                "ascii"
            )
        with opener.open(
            http_request(self.realm + "?" + query, headers=headers_for_issuer), timeout=timeout
        ) as response:
            data = response.read(65537)
            if getattr(response, "status", 200) != 200 or len(data) > 65536:
                raise PullError("Invalid bearer token response")
        try:
            result = _strict_json_bytes(data)
        except (ValueError, RecursionError):
            raise PullError("Invalid bearer token JSON") from None
        if not isinstance(result, dict):
            raise PullError("Invalid bearer token payload")
        token = result.get("token", result.get("access_token"))
        if (
            not isinstance(token, str)
            or not re.fullmatch(r"[A-Za-z0-9._~+/-]{1,16384}=*", token)
            or result.get("access_token", token) != token
        ):
            raise PullError("Malformed bearer token")
        self.token = token
        return request()
