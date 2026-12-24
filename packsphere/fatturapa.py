"""Offline TD01 export from a reviewed EUR draft. No submission, payment or signature."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal
from xml.etree import ElementTree as ET

from pydantic import BaseModel, ConfigDict, Field, model_validator

NS = "http://ivaservizi.agenziaentrate.gov.it/docs/xsd/fatture/v1.2"
ET.register_namespace("p", NS)


class Party(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80, pattern=r"^[ -~ -ÿ]+$")
    vat: str = Field(pattern=r"^[0-9]{11}$")
    address: str = Field(min_length=1, max_length=60, pattern=r"^[ -~ -ÿ]+$")
    postcode: str = Field(pattern=r"^[0-9]{5}$")
    city: str = Field(min_length=1, max_length=60, pattern=r"^[ -~ -ÿ]+$")
    province: str = Field(pattern=r"^[A-Z]{2}$")

    @model_validator(mode="after")
    def validate_vat(self):
        digits = list(map(int, self.vat))
        if not any(digits) or sum(n if i % 2 == 0 else 2 * n - (9 if n >= 5 else 0) for i, n in enumerate(digits)) % 10:
            raise ValueError("Invalid VAT checksum")
        return self


class Invoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seller: Party
    buyer: Party
    number: str = Field(pattern=r"^[A-Za-z0-9/._-]{1,20}$")
    issued: date
    sequence: str = Field(pattern=r"^[A-Za-z0-9]{1,5}$")
    format: Literal["FPR12", "FPA12"]
    recipient: str = Field(pattern=r"^[A-Z0-9]{6,7}$")
    collection: Literal["I", "D", "S"]

    @model_validator(mode="after")
    def validate_profile(self):
        if (
            len(self.recipient) != (6 if self.format == "FPA12" else 7)
            or self.recipient in {"XXXXXXX", "000000"}
            or self.buyer.vat == self.seller.vat
            or not any(c.isdigit() for c in self.number)
        ):
            raise ValueError("Invalid invoice details")
        return self


def node(parent, name, value=None):
    child = ET.SubElement(parent, name)
    if value is not None:
        child.text = str(value)
    return child


def identity(parent, name, vat):
    child = node(parent, name)
    node(child, "IdPaese", "IT")
    node(child, "IdCodice", vat)


def company(header, name, party, seller=False):
    company_node = node(header, name)
    info = node(company_node, "DatiAnagrafici")
    identity(info, "IdFiscaleIVA", party.vat)
    node(node(info, "Anagrafica"), "Denominazione", party.name)
    if seller:
        node(info, "RegimeFiscale", "RF01")
    address = node(company_node, "Sede")
    for field, value in (
        ("Indirizzo", party.address),
        ("CAP", party.postcode),
        ("Comune", party.city),
        ("Provincia", party.province),
        ("Nazione", "IT"),
    ):
        node(address, field, value)


def render(doc, invoice):
    rate = Decimal(doc["tax_rate_percent"])
    net, tax, total = (Decimal(doc[k]) for k in ("subtotal_eur", "tax_eur", "total_eur"))
    if (
        doc["currency"] != "EUR"
        or net <= 0
        or total >= 10**11
        or rate <= 0
        or rate >= 100
        or any(v != v.quantize(Decimal("0.01")) for v in (net, rate, tax, total))
        or tax != (net * rate / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        or total != net + tax
    ):
        raise ValueError("Require positive taxable EUR draft with consistent VAT")
    root = ET.Element(f"{{{NS}}}FatturaElettronica", versione=invoice.format)
    header = node(root, "FatturaElettronicaHeader")
    transport = node(header, "DatiTrasmissione")
    identity(transport, "IdTrasmittente", invoice.seller.vat)
    node(transport, "ProgressivoInvio", invoice.sequence)
    node(transport, "FormatoTrasmissione", invoice.format)
    node(transport, "CodiceDestinatario", invoice.recipient)
    company(header, "CedentePrestatore", invoice.seller, True)
    company(header, "CessionarioCommittente", invoice.buyer)
    body = node(root, "FatturaElettronicaBody")
    general = node(node(body, "DatiGenerali"), "DatiGeneraliDocumento")
    node(general, "TipoDocumento", "TD01")
    node(general, "Divisa", "EUR")
    node(general, "Data", invoice.issued.isoformat())
    node(general, "Numero", invoice.number)
    node(general, "ImportoTotaleDocumento", f"{total:.2f}")
    goods = node(body, "DatiBeniServizi")
    line = node(goods, "DettaglioLinee")
    node(line, "NumeroLinea", 1)
    node(
        line,
        "Descrizione",
        f"PackSphere {doc['plan']} - {doc['period_start']} / {doc['period_end']} UTC (fine esclusa)",
    )
    node(line, "PrezzoUnitario", f"{net:.2f}")
    node(line, "PrezzoTotale", f"{net:.2f}")
    node(line, "AliquotaIVA", f"{rate:.2f}")
    summary = node(goods, "DatiRiepilogo")
    node(summary, "AliquotaIVA", f"{rate:.2f}")
    node(summary, "ImponibileImporto", f"{net:.2f}")
    node(summary, "Imposta", f"{tax:.2f}")
    node(summary, "EsigibilitaIVA", invoice.collection)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
