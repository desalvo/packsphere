import hashlib
import os
from pathlib import Path
from defusedxml.ElementTree import fromstring
import pytest
from packsphere.fatturapa import Invoice, render, NS
from test_core import auth


def vat(n):
    digits = list(map(int, n))
    total = sum(x if i % 2 == 0 else 2 * x - (9 if x > 4 else 0) for i, x in enumerate(digits))
    return n + str(-total % 10)


def details(fmt="FPR12"):
    party = dict(name="Esempio & Prova", address="Via Prova 1", postcode="00100", city="Roma", province="RM")
    return dict(
        number="24/A",
        issued="2026-12-24",
        sequence="T001",
        format=fmt,
        recipient="ABCDEF1" if fmt == "FPR12" else "ABCDEF",
        collection="I" if fmt == "FPR12" else "S",
        seller=dict(**party, vat=vat("0000000001")),
        buyer=dict(**party, vat=vat("0000000002")),
    )


@pytest.mark.parametrize("fmt", ["FPA12", "FPR12"])
def test_reviewed_export(client, fmt):
    h = auth(client)
    root = "/api/tenants/default"
    r = client.post(
        root + "/ledger",
        headers=h,
        json=dict(event_key="usage-export", kind="upload_bytes", quantity=100000000, unit="bytes"),
    )
    assert r.status_code == 201
    draft = client.post(
        root + "/billing/drafts",
        headers={**h, "Idempotency-Key": "sample_001"},
        params=dict(start="2001-01-01T00:00:00Z", end="2099-01-01T00:00:00Z", plan="developer", tax_rate="22"),
    )
    assert draft.status_code == 201
    path = root + "/billing/drafts/" + str(draft.json()["id"])
    payload = details(fmt)
    headers = {**h, "If-Match-Digest": "0" * 64}

    def send():
        return client.post(path + "/fatturapa.xml", headers=headers, json=payload)

    assert send().status_code == 409
    review = client.post(path + "/review?action=reviewed", headers=headers)
    assert review.status_code == 200
    assert send().status_code == 412
    headers["If-Match-Digest"] = review.json()["head_sha256"]
    xml = send()
    assert xml.status_code == 200 and xml.content == send().content
    assert xml.headers["X-Submission-Status"] == "not-submitted" and xml.headers["Cache-Control"] == "no-store"
    assert xml.headers["X-Content-SHA256"] == hashlib.sha256(xml.content).hexdigest()
    root = fromstring(xml.content)
    assert root.tag == "{" + NS + "}FatturaElettronica" and root.attrib["versione"] == fmt
    assert root.findtext(".//ImportoTotaleDocumento") == "1.22"
    assert root.findtext(".//Denominazione") == payload["seller"]["name"]
    assert root.findtext(".//EsigibilitaIVA") == payload["collection"]
    schema = os.getenv("PACKSPHERE_TEST_XSD")
    if os.getenv("GITHUB_ACTIONS") == "true":
        assert schema, "RC qualification requires both XSD checks"
    if schema:
        from lxml import etree

        parser = etree.XMLParser(no_network=True, resolve_entities=False)
        xsd = etree.XMLSchema(etree.parse(str(Path(schema)), parser))
        xsd.assertValid(etree.fromstring(xml.content, parser))
    assert client.post(path + "/review?action=void", headers=headers).status_code == 200
    assert send().status_code == 409


def test_reject_invalid_tax_data():
    for field, value in [
        ("recipient", "ABCDEF"),
        ("number", "no"),
        ("sequence", "123456"),
        ("issued", "2026-02-31"),
        ("collection", "X"),
    ]:
        with pytest.raises(ValueError):
            Invoice(**{**details(), field: value})
    payload = details()
    payload["buyer"]["vat"] = "0" * 11
    with pytest.raises(ValueError):
        Invoice(**payload)
    for vat_rate, tax, total in [("0", "0", "1"), ("22", "0.23", "1.23"), ("22", "0.22", "1.23")]:
        with pytest.raises(ValueError):
            render(
                dict(currency="EUR", subtotal_eur="1", tax_rate_percent=vat_rate, tax_eur=tax, total_eur=total),
                Invoice(**details()),
            )
