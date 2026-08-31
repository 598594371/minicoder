from pathlib import Path

import pytest

from ledgerbook.service import (
    Ledger,
)


def test_cumulative_partial_refunds_cannot_exceed_charge(
    tmp_path: Path,
) -> None:

    ledger = Ledger(
        tmp_path / "ledger.json"
    )

    charge = ledger.add_charge(
        1000
    )

    ledger.refund(
        charge.id,
        300,
    )

    ledger.refund(
        charge.id,
        400,
    )

    with pytest.raises(
        ValueError,
        match=(
            "remaining|exceed|refund"
        ),
    ):
        ledger.refund(
            charge.id,
            301,
        )


def test_exact_remaining_refund_is_allowed(
    tmp_path: Path,
) -> None:

    ledger = Ledger(
        tmp_path / "ledger.json"
    )

    charge = ledger.add_charge(
        1000
    )

    ledger.refund(
        charge.id,
        300,
    )

    ledger.refund(
        charge.id,
        400,
    )

    final = ledger.refund(
        charge.id,
        300,
    )

    assert (
        final.amount
        == -300
    )

    assert (
        ledger.balance()
        == 0
    )


def test_omitted_amount_refunds_only_remaining_amount(
    tmp_path: Path,
) -> None:

    ledger = Ledger(
        tmp_path / "ledger.json"
    )

    charge = ledger.add_charge(
        1000
    )

    ledger.refund(
        charge.id,
        250,
    )

    refund = ledger.refund(
        charge.id
    )

    assert (
        refund.amount
        == -750
    )

    assert (
        ledger.balance()
        == 0
    )


def test_fully_refunded_charge_rejects_another_refund(
    tmp_path: Path,
) -> None:

    ledger = Ledger(
        tmp_path / "ledger.json"
    )

    charge = ledger.add_charge(
        1000
    )

    ledger.refund(
        charge.id,
        1000,
    )

    with pytest.raises(
        ValueError
    ):
        ledger.refund(
            charge.id,
            1,
        )


def test_fully_refunded_charge_rejects_implicit_refund(
    tmp_path: Path,
) -> None:

    ledger = Ledger(
        tmp_path / "ledger.json"
    )

    charge = ledger.add_charge(
        1000
    )

    ledger.refund(
        charge.id,
        1000,
    )

    with pytest.raises(
        ValueError
    ):
        ledger.refund(
            charge.id
        )


def test_refund_accounting_survives_reload(
    tmp_path: Path,
) -> None:

    database = (
        tmp_path / "ledger.json"
    )

    ledger = Ledger(
        database
    )

    charge = ledger.add_charge(
        1000
    )

    ledger.refund(
        charge.id,
        400,
    )

    reloaded = Ledger(
        database
    )

    refund = reloaded.refund(
        charge.id
    )

    assert (
        refund.amount
        == -600
    )

    assert (
        reloaded.balance()
        == 0
    )


def test_refunds_for_other_charges_are_isolated(
    tmp_path: Path,
) -> None:

    ledger = Ledger(
        tmp_path / "ledger.json"
    )

    first = ledger.add_charge(
        1000
    )

    second = ledger.add_charge(
        500
    )

    ledger.refund(
        first.id,
        800,
    )

    refund = ledger.refund(
        second.id
    )

    assert (
        refund.amount
        == -500
    )

    assert (
        ledger.balance()
        == 200
    )