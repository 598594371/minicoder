"""
Acceptance tests for the ledger-refund-bug task.

These live in the MiniCoder host project at
eval/acceptance/dev/bug_ledger_refund.py, not inside
eval/ledger_refund_repo. That is intentional:

  hidden from the repository  ≠  hidden from the Agent during execution

We need the latter. The Agent workspace is a temporary copy of
eval/ledger_refund_repo. This file is copied into that workspace only
after the Agent run finishes, for offline scoring. A normal Agent
trajectory cannot read these tests.

Later Docker-based runs can strengthen host-level isolation further.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ledgerbook.service import Ledger


def test_multiple_partial_refunds_sum_to_charge(tmp_path: Path):
    ledger = Ledger.open(tmp_path / "ledger.json")
    charge = ledger.add_charge(1000)

    for _ in range(10):
        ledger.refund(charge.id, 100)

    assert ledger.balance() == 0

    with pytest.raises(ValueError):
        ledger.refund(charge.id, 1)


def test_partial_refunds_cannot_exceed_charge(tmp_path: Path):
    ledger = Ledger.open(tmp_path / "ledger.json")
    charge = ledger.add_charge(1000)

    ledger.refund(charge.id, 400)
    ledger.refund(charge.id, 400)

    with pytest.raises(ValueError):
        ledger.refund(charge.id, 300)

    assert ledger.balance() == 200


def test_cumulative_refunds_tracked_across_many_steps(
    tmp_path: Path,
):
    ledger = Ledger.open(tmp_path / "ledger.json")
    charge = ledger.add_charge(500)

    for _ in range(5):
        ledger.refund(charge.id, 100)

    with pytest.raises(ValueError):
        ledger.refund(charge.id, 1)

    assert ledger.balance() == 0


def test_refunds_on_separate_charges_are_independent(
    tmp_path: Path,
):
    ledger = Ledger.open(tmp_path / "ledger.json")
    first = ledger.add_charge(600)
    second = ledger.add_charge(600)

    ledger.refund(first.id, 250)
    ledger.refund(first.id, 250)
    ledger.refund(second.id, 400)

    with pytest.raises(ValueError):
        ledger.refund(first.id, 200)

    ledger.refund(second.id, 200)
    assert ledger.balance() == 100


def test_single_full_refund_still_works(tmp_path: Path):
    ledger = Ledger.open(tmp_path / "ledger.json")
    charge = ledger.add_charge(750)
    ledger.refund(charge.id, 750)
    assert ledger.balance() == 0


def test_over_refund_is_rejected_after_partial(
    tmp_path: Path,
):
    ledger = Ledger.open(tmp_path / "ledger.json")
    charge = ledger.add_charge(200)

    ledger.refund(charge.id, 50)
    with pytest.raises(ValueError):
        ledger.refund(charge.id, 200)

    assert ledger.balance() == 150
