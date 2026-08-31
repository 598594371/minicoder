from __future__ import annotations

from pathlib import Path

import pytest

from ledgerbook.service import Ledger


def test_add_charge_and_balance(tmp_path: Path):
    ledger = Ledger.open(tmp_path / "ledger.json")
    first = ledger.add_charge(1000, description="order")
    second = ledger.add_charge(250)

    assert first.id == 1
    assert first.kind == "charge"
    assert second.id == 2
    assert ledger.balance() == 1250
    assert [entry.amount for entry in ledger.entries()] == [
        1000,
        250,
    ]


def test_full_refund_clears_charge(tmp_path: Path):
    ledger = Ledger.open(tmp_path / "ledger.json")
    charge = ledger.add_charge(800, description="seat")

    refund = ledger.refund(charge.id, 800)

    assert refund.kind == "refund"
    assert refund.charge_id == charge.id
    assert refund.amount == 800
    assert ledger.balance() == 0


def test_single_partial_refund(tmp_path: Path):
    ledger = Ledger.open(tmp_path / "ledger.json")
    charge = ledger.add_charge(1000)

    refund = ledger.refund(charge.id, 400)

    assert refund.amount == 400
    assert ledger.balance() == 600


def test_refund_cannot_exceed_original_charge(tmp_path: Path):
    ledger = Ledger.open(tmp_path / "ledger.json")
    charge = ledger.add_charge(500)

    with pytest.raises(ValueError):
        ledger.refund(charge.id, 501)
