import pytest

from app.adapters.tally.parse_billwise_debtors import parse_billwise_debtor_ageing


def test_billwise_parser_is_blocked_until_verified_live_sample_exists():
    with pytest.raises(NotImplementedError, match="verified live Tally response"):
        parse_billwise_debtor_ageing("<synthetic/>")
