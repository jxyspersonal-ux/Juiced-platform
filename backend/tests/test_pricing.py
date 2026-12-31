import pytest
from app.pricing import calculate_net_distribution, list_rental_plans


def test_catalog_exposes_only_fixed_duration_plans_until_all_day_policy_is_set():
    plans=list_rental_plans()
    assert [(p["plan_id"],p["amount_minor"],p["duration_minutes"]) for p in plans] == [
        ("30_minutes",600,30),("1_hour",900,60),("2_hours",1500,120)
    ]


def test_commission_uses_actual_post_stripe_fee_net():
    assert calculate_net_distribution(600,47) == {
        "gross_minor":600,"stripe_fee_minor":47,"net_after_stripe_minor":553,
        "location_commission_minor":83,"juiced_net_minor":470
    }


@pytest.mark.parametrize("gross,fee", [(0,0),(-1,0),(100,-1),(100,101),(True,0),(100,False)])
def test_invalid_commission_inputs_are_rejected(gross,fee):
    with pytest.raises(ValueError):
        calculate_net_distribution(gross,fee)
