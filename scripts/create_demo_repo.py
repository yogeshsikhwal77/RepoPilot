from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo_repo"


SOURCE = """def calculate_price(price, discount_percent):
    if price < 0:
        raise ValueError("Invalid price")

    if not 0 <= discount_percent <= 100:
        raise ValueError("Invalid discount")

    discount = price * discount_percent / 100

    return price + discount
"""


TESTS = """import pytest

from pricing import calculate_price


@pytest.mark.parametrize(
    "price, discount, expected",
    [
        (100, 10, 90),
        (200, 25, 150),
        (100, 100, 0),
    ],
)
def test_discount(price, discount, expected):
    assert calculate_price(price, discount) == expected


@pytest.mark.parametrize(
    "price, discount",
    [
        (-100, 10),
        (100, -10),
        (100, 110),
    ],
)
def test_validation(price, discount):
    with pytest.raises(ValueError):
        calculate_price(price, discount)
"""


def main():
    if DEMO.exists():
        print(f"Demo repository already exists: {DEMO}")
        print("Existing files were not modified.")
        return

    DEMO.mkdir()

    (DEMO / "pricing.py").write_bytes(
        SOURCE.encode("utf-8")
    )

    (DEMO / "test_pricing.py").write_bytes(
        TESTS.encode("utf-8")
    )

    print(f"Demo repository created: {DEMO}")


if __name__ == "__main__":
    main()