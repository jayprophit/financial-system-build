"""Messaging standards: FIX 4.4 builders and ISO 20022 pain.001 export."""
from __future__ import annotations

from .store_audit import ApiError, iso_now


def _fix_field(tag: int, value) -> str:
    return f"{tag}={str(value).replace(chr(1), ' ')}\x01"


def _frame(fields: list) -> str:
    body = "".join(fields)
    raw = "8=FIX.4.4\x019=" + str(len(body)) + "\x01" + body
    checksum = sum(raw.encode("utf-8")) % 256
    return raw + "10=" + f"{checksum:03d}" + "\x01"


def build_fix_new_order(order: dict, sender: str = "FINSYS", target: str = "VENUE", seq: int = 1) -> str:
    """FIX 4.4 NewOrderSingle (35=D) with body length (9) and checksum (10)."""
    if not order.get("symbol") or order.get("side") not in ("buy", "sell") or not order.get("qty"):
        raise ApiError(422, "invalid_order", "symbol, side and qty are required")
    now = iso_now().replace("-", "").replace(":", "").replace("T", "-")[:17] + "000"
    side = "1" if order["side"] == "buy" else "2"
    otype = {"market": "1", "limit": "2", "stop": "3", "stop_limit": "4"}.get(order.get("order_type", "market"), "1")
    tif = {"day": "0", "gtc": "1", "ioc": "3", "fok": "4"}.get(order.get("time_in_force", "gtc"), "1")
    fields = [
        _fix_field(35, "D"), _fix_field(49, sender), _fix_field(56, target), _fix_field(34, seq),
        _fix_field(52, now), _fix_field(11, order.get("client_order_id", "ORD1")[:36]),
        _fix_field(55, order["symbol"].upper()), _fix_field(54, side), _fix_field(60, now),
        _fix_field(40, otype),
    ]
    if order.get("order_type") in ("limit", "stop_limit"):
        fields.append(_fix_field(44, f"{float(order.get('limit_price_minor', 0)) / 100.0:.2f}"))
    if order.get("order_type") in ("stop", "stop_limit"):
        fields.append(_fix_field(99, f"{float(order.get('stop_price_minor', 0)) / 100.0:.2f}"))
    fields += [_fix_field(59, tif), _fix_field(38, order["qty"]), _fix_field(21, "1")]
    return _frame(fields)


def build_fix_execution_report(order: dict, exec_type: str = "0", ord_status: str = "0", seq: int = 1) -> str:
    """FIX 4.4 ExecutionReport (35=8). exec_type 0=new, F=trade, 8=rejected; ord_status 0=new, 2=filled, 8=rejected."""
    now = iso_now().replace("-", "").replace(":", "").replace("T", "-")[:17] + "000"
    side = "1" if order.get("side") == "buy" else "2"
    fields = [
        _fix_field(35, "8"), _fix_field(49, "VENUE"), _fix_field(56, "FINSYS"), _fix_field(34, seq),
        _fix_field(52, now), _fix_field(37, str(order.get("id", "0"))), _fix_field(11, order.get("client_order_id", "ORD1")),
        _fix_field(17, f"EXEC{order.get('id', 0)}"), _fix_field(150, exec_type), _fix_field(39, ord_status),
        _fix_field(55, order.get("symbol", "")), _fix_field(54, side), _fix_field(151, order.get("qty", 0)),
    ]
    if order.get("filled_price_minor"):
        fields.append(_fix_field(31, f"{float(order['filled_price_minor']) / 100.0:.2f}"))
    if order.get("reason"):
        fields.append(_fix_field(58, str(order["reason"])[:100]))
    return _frame(fields)


def parse_fix(message: str) -> dict:
    """Parse a pipe- or SOH-delimited FIX message into {tag: value}."""
    text = message.replace("\x01", "|")
    out = {}
    for part in text.strip("|").split("|"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v
    return out


def iso20022_pain001(payments: list, debtor_name: str = "Financial System Build", debtor_iban: str = "GB00TEST00000000000000",
                     currency: str = "GBP", creation_time: str | None = None) -> str:
    """Build a minimal ISO 20022 pain.001.001.09 customer credit transfer document."""
    if not isinstance(payments, list) or not payments:
        raise ApiError(422, "invalid_payments", "payments must be a non-empty list")
    now = (creation_time or iso_now())[:19]
    total = 0.0
    tx_blocks = []
    for i, p in enumerate(payments, 1):
        amount = float(p.get("amount", 0))
        if amount <= 0:
            raise ApiError(422, "invalid_payments", f"payment {i}: amount must be positive")
        if not p.get("iban"):
            raise ApiError(422, "invalid_payments", f"payment {i}: iban is required")
        total += amount
        tx_blocks.append(f"""    <CdtTrfTxInf>
      <PmtId><EndToEndId>{_xml(p.get('end_to_end_id', 'E2E-%03d' % i))}</EndToEndId></PmtId>
      <Amt><InstdAmt Ccy="{_xml(p.get('currency', currency))}">{amount:.2f}</InstdAmt></Amt>
      <Cdtr><Nm>{_xml(p.get('creditor_name', 'Creditor %d' % i))}</Nm></Cdtr>
      <CdtrAcct><Id><IBAN>{_xml(p['iban'])}</IBAN></Id></CdtrAcct>
      <RmtInf><Ustrd>{_xml(p.get('reference', 'payment %d' % i))}</Ustrd></RmtInf>
    </CdtTrfTxInf>""")
    nb = len(payments)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.09">
  <CstmrCdtTrfInitn>
    <GrpHdr>
      <MsgId>FIN-{now.replace('-', '').replace(':', '').replace('T', '')}</MsgId>
      <CreDtTm>{now}</CreDtTm>
      <NbOfTxs>{nb}</NbOfTxs>
      <CtrlSum>{total:.2f}</CtrlSum>
      <InitgPty><Nm>{_xml(debtor_name)}</Nm></InitgPty>
    </GrpHdr>
    <PmtInf>
      <PmtInfId>PMT-{now[:10].replace('-', '')}</PmtInfId>
      <PmtMtd>TRF</PmtMtd>
      <NbOfTxs>{nb}</NbOfTxs>
      <CtrlSum>{total:.2f}</CtrlSum>
      <Dbtr><Nm>{_xml(debtor_name)}</Nm></Dbtr>
      <DbtrAcct><Id><IBAN>{_xml(debtor_iban)}</IBAN></Id></DbtrAcct>
{chr(10).join(tx_blocks)}
    </PmtInf>
  </CstmrCdtTrfInitn>
</Document>
"""


def _xml(s) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
