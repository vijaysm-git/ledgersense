import io
from datetime import date, timedelta
from decimal import Decimal

from openpyxl import Workbook
import pytest

from app.core import (
    StockMovement,
    parse_stock_ageing_upload,
    parse_stock_upload,
    parse_upload,
    stock_positions,
)


AS_OF = date(2026, 10, 7)


def movement(day, movement_type, quantity, movement_id, **overrides):
    values = {
        "id": movement_id,
        "movement_date": date.fromisoformat(day),
        "customer_name": "Customer A",
        "item_name": "Bearing",
        "item_code": "BR-1",
        "movement_type": movement_type,
        "quantity": Decimal(str(quantity)),
        "unit": "pcs",
    }
    values.update(overrides)
    return StockMovement(**values)


def test_parses_stock_movement_csv_and_normalizes_movement_types():
    content = (
        "Date,Customer,Item Code,Item Name,Movement Type,Quantity,Unit,Reference,Notes\n"
        "2026-10-01,Customer A,BR-1,Bearing,Issued,10,pcs,DN-1,Initial issue\n"
        "2026-10-02,Customer A,BR-1,Bearing,Sold,2,pcs,INV-1,\n"
    ).encode()

    rows = parse_stock_upload("stock.csv", content)

    assert [row.movement_type for row in rows] == ["issue", "consumption"]
    assert rows[0].quantity == Decimal("10")
    assert rows[1].reference == "INV-1"


def test_parses_stock_movement_excel_dates():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Date", "Customer", "Item Name", "Movement Type", "Quantity", "Unit"])
    sheet.append([date(2026, 10, 1), "Customer A", "Bearing", "Issue", 12, "pcs"])
    content = io.BytesIO()
    workbook.save(content)

    rows = parse_stock_upload("stock.xlsx", content.getvalue())

    assert rows[0].movement_date == date(2026, 10, 1)
    assert rows[0].quantity == Decimal("12")


def test_parses_tally_stock_ageing_report_with_quantity_and_value_buckets():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Stock Ageing Analysis"])
    sheet.append(["1-Apr-26 to 7-Oct-26"])
    sheet.append(["Particulars", None, "Total", "(< 60 days)", None, "60 to 90 days", None, "(> 90 days)", None, "Negative Stock"])
    sheet.append([None, None, "Quantity", "Quantity", "Value", "Quantity", "Value", "Quantity", "Value", "Quantity"])
    sheet.append(["Bearing", None, 100, 40, 4000, 20, 3000, 35, 7000, 5])
    sheet.append(["Alternator", None, 12, 12, 6000, 0, 0, 0, 0, 0])
    sheet.append(["Total", None, 112, 52, 10000, 20, 3000, 35, 7000, 5])
    content = io.BytesIO()
    workbook.save(content)

    report = parse_stock_ageing_upload("STOCKAGEING.xlsx", content.getvalue())

    assert report["report_title"] == "Stock Ageing Analysis"
    assert report["report_period"] == "1-Apr-26 to 7-Oct-26"
    assert [item.item_name for item in report["items"]] == ["Bearing", "Alternator"]
    assert report["items"][0].total_quantity == Decimal("100")
    assert report["items"][0].negative_stock_quantity == Decimal("5")
    assert report["items"][0].over_90_value == Decimal("7000")


def test_stock_ageing_parser_rejects_movement_template():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Date", "Customer", "Item Name", "Movement Type", "Quantity", "Unit"])
    sheet.append([date(2026, 10, 1), "Customer A", "Bearing", "Issue", 2, "pcs"])
    content = io.BytesIO()
    workbook.save(content)

    with pytest.raises(ValueError, match="Could not find a Tally Stock Ageing Analysis table"):
        parse_stock_ageing_upload("stock.xlsx", content.getvalue())


def test_requires_standard_movement_columns_and_positive_quantities():
    with pytest.raises(ValueError, match="missing required columns"):
        parse_stock_upload("stock.csv", b"Customer,Item,Quantity\nCustomer A,Bearing,2\n")
    with pytest.raises(ValueError, match="positive finite number"):
        parse_stock_upload(
            "stock.csv",
            b"Date,Customer,Item Name,Movement Type,Quantity,Unit\n"
            b"2026-10-01,Customer A,Bearing,Issue,0,pcs\n",
        )


def test_receivables_import_explains_when_given_stock_movement_file():
    stock_csv = (
        "Date,Customer,Item Name,Movement Type,Quantity,Unit\n"
        "2026-10-01,Customer A,Bearing,Issue,2,pcs\n"
    ).encode()

    with pytest.raises(ValueError, match="Stock movements → Import movements"):
        parse_upload("stock.csv", stock_csv)


def test_fifo_consumption_reduces_oldest_issue_lots_first():
    positions = stock_positions(
        [
            movement("2026-06-01", "issue", 5, 1),
            movement("2026-08-01", "issue", 5, 2),
            movement("2026-09-27", "consumption", 6, 3),
        ],
        AS_OF,
        deadstock_days=90,
    )

    assert len(positions) == 1
    assert positions[0]["quantity"] == 4.0
    assert positions[0]["ageing"] == {
        "0_30": 0.0,
        "31_60": 0.0,
        "61_90": 4.0,
        "over_90": 0.0,
    }
    assert positions[0]["is_deadstock"] is False


def test_return_reduces_balance_and_inactive_stock_is_flagged():
    positions = stock_positions(
        [
            movement("2026-04-01", "issue", 10, 1),
            movement("2026-06-01", "return", 2, 2),
        ],
        AS_OF,
        deadstock_days=90,
    )

    assert positions[0]["quantity"] == 8.0
    assert positions[0]["ageing"]["over_90"] == 8.0
    assert positions[0]["inactive_days"] == 128
    assert positions[0]["is_deadstock"] is True


def test_ageing_buckets_use_inclusive_30_60_and_90_day_boundaries():
    movements = [
        movement((AS_OF - timedelta(days=age)).isoformat(), "issue", 1, index)
        for index, age in enumerate((0, 30, 31, 60, 61, 90, 91), start=1)
    ]

    positions = stock_positions(movements, AS_OF, deadstock_days=90)

    assert positions[0]["ageing"] == {
        "0_30": 2.0,
        "31_60": 2.0,
        "61_90": 2.0,
        "over_90": 1.0,
    }


def test_rejects_consumption_or_return_above_customer_held_quantity():
    with pytest.raises(ValueError, match="exceeds the quantity held"):
        stock_positions(
            [movement("2026-10-01", "consumption", 1, 1)],
            AS_OF,
            deadstock_days=90,
        )


def test_rejects_mixed_units_for_the_same_customer_item():
    with pytest.raises(ValueError, match="units must match"):
        stock_positions(
            [
                movement("2026-10-01", "issue", 10, 1),
                movement("2026-10-02", "consumption", 1, 2, unit="box"),
            ],
            AS_OF,
            deadstock_days=90,
        )
