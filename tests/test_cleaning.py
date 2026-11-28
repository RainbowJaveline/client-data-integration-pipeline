import pytest
from app import cleaning


@pytest.mark.parametrize("raw, expected", [
    ("2026-03-15", "2026-03-15"),
    ("15/03/2026", "2026-03-15"),
    ("15-03-2026", "2026-03-15"),
    ("Mar 15, 2026", "2026-03-15"),
    ("15.03.26", "2026-03-15"),
    ("15.03.2026", "2026-03-15"),
])
def test_date_formats(raw, expected):
    assert cleaning.clean_date(raw) == expected


def test_blank_date_is_none():
    assert cleaning.clean_date("  ") is None


def test_bad_date_raises():
    with pytest.raises(ValueError):
        cleaning.clean_date("soon")


def test_price_currency_text():
    assert cleaning.clean_price("₹1,299") == 1299.0


@pytest.mark.parametrize("bad", ["abc", "-5", "nan"])
def test_bad_prices(bad):
    with pytest.raises(ValueError):
        cleaning.clean_price(bad)


def test_sku_cleaned_and_required():
    assert cleaning.clean_sku("  sku-12 ") == "SKU-12"
    with pytest.raises(cleaning.MissingRequired):
        cleaning.clean_sku("")


def test_quantity_rules():
    assert cleaning.clean_quantity("3") == 3
    assert cleaning.clean_quantity("2.0") == 2
    for bad in ["-2", "2.5", "two"]:
        with pytest.raises(ValueError):
            cleaning.clean_quantity(bad)


def test_platform_normalized():
    assert cleaning.clean_platform("flipkart ") == "Flipkart"