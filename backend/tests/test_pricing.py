import pytest

from app.pricing import calculate_net_distribution, list_rental_plans


def test_rental_catalog_has_the_four_agreed_customer_prices():
    plans = list_rental_plans()
    assert [(p["plan_id"], p["amount_minor"]) for p in plans] == [
        ("30_minutes", 600),
        ("1_hour", 900),
        ("2_hours", 1500),
        ("all_day", 3000),
    ]
    assert [p["duration_minutes"] for p in plans] == [30, 60, 120, 1440]


def test_location_commission_is_15_percent_of_actual_post_fee_net():
    # Example actual fee is supplied as input; no processor fee rate is assumed.
    split = calculate_net_distribution(gross_minor=600, stripe_fee_minor=47)
    assert split == {
        "gross_minor": 600,
        "stripe_fee_minor": 47,
        "net_after_stripe_minor": 553,
        "location_commission_minor": 83,
        "juiced_net_minor": 470,
    }


def test_commission_rounds_half_up_to_whole_cents():
    split = calculate_net_distribution(gross_minor=10, stripe_fee_minor=0)
    assert split["location_commission_minor"] == 2


@pytest.mark.parametrize(
    ("gross", "fee"),
    [(0, 0), (-1, 0), (100, -1), (100, 101), (True, 0), (100, False)],
)
def test_distribution_rejects_invalid_money_values(gross, fee):
    with pytest.raises(ValueError):
        calculate_net_distribution(gross, fee)


def test_distribution_reconciles_exactly_to_net_proceeds():
    split = calculate_net_distribution(gross_minor=3000, stripe_fee_minor=0)
    assert (
        split["location_commission_minor"] + split["juiced_net_minor"]
        == split["net_after_stripe_minor"]
    )
