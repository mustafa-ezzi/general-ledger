"""Stock changes only inside these functions, together with the ledger row."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.db import connection, transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from inventory.models import DocumentSequence, InventoryMovement, Warehouse, WarehouseStock
from parties.models import Party
from products.images import delete_image
from products.models import Product
from purchases.models import PurchaseInvoice, PurchaseLine
from sales.models import SalesInvoice, SalesLine

MONEY_PLACES = Decimal("0.01")
QTY_PLACES = Decimal("0.001")
SUPPLIER_TYPES = {Party.SUPPLIER, Party.BOTH}
CUSTOMER_TYPES = {Party.CUSTOMER, Party.BOTH}


class StockError(Exception):
    def __init__(self, detail, shortages=None):
        super().__init__(detail)
        self.detail = detail
        self.shortages = shortages or []


def lock_qs(qs):
    if connection.features.has_select_for_update:
        return qs.select_for_update()
    return qs


def stock_error_body(exc):
    body = {"detail": exc.detail}
    if exc.shortages:
        body["shortages"] = [
            {
                "product_id": row["product_id"],
                "name": row["name"],
                "sku": row["sku"],
                "available": str(row["available"]),
                "requested": str(row["requested"]),
            }
            for row in exc.shortages
        ]
    return body


def as_decimal(value):
    try:
        if isinstance(value, Decimal):
            return value
        return Decimal(str(value).strip())
    except (InvalidOperation, AttributeError):
        raise StockError("Enter a valid number.")


def money(value):
    return as_decimal(value).quantize(MONEY_PLACES, rounding=ROUND_HALF_UP)


def qty(value):
    return as_decimal(value).quantize(QTY_PLACES, rounding=ROUND_HALF_UP)


def allocate_number(key, prefix):
    DocumentSequence.objects.get_or_create(key=key)
    sequence = lock_qs(DocumentSequence.objects.all()).get(key=key)
    sequence.last_value += 1
    sequence.save(update_fields=["last_value"])
    return f"{prefix}-{sequence.last_value:04d}"


def lock_products(product_ids):
    ids = sorted({product_id for product_id in product_ids})
    rows = list(lock_qs(Product.objects.filter(id__in=ids)).order_by("id"))
    found = {row.id: row for row in rows}
    if len(found) != len(ids):
        raise StockError("A selected product was not found.")
    return found


def get_default_warehouse():
    warehouse = Warehouse.objects.filter(is_default=True, is_active=True).order_by("id").first()
    if warehouse:
        return warehouse
    warehouse = Warehouse.objects.filter(is_active=True).order_by("id").first()
    if warehouse:
        return warehouse
    return Warehouse.objects.create(name="Main", is_default=True, is_active=True)


def resolve_warehouse(warehouse_id, *, allow_inactive=False):
    if not warehouse_id:
        raise StockError("Choose a warehouse.")
    try:
        warehouse = Warehouse.objects.get(pk=warehouse_id)
    except (Warehouse.DoesNotExist, ValueError, TypeError):
        raise StockError("That warehouse was not found.")
    if not warehouse.is_active and not allow_inactive:
        raise StockError(f"{warehouse.name} is inactive and cannot be used.")
    return warehouse


def warehouse_qty(warehouse_id, product_id):
    row = WarehouseStock.objects.filter(warehouse_id=warehouse_id, product_id=product_id).first()
    return qty(row.quantity) if row else Decimal("0.000")


def ensure_stock(locked, totals, detail, warehouse):
    shortages = []
    for product_id, need in totals.items():
        product = locked.get(product_id)
        if product is None:
            raise StockError("A selected product was not found.")
        available = warehouse_qty(warehouse.id, product_id)
        if available < need:
            shortages.append(
                {
                    "product_id": product.id,
                    "name": product.name,
                    "sku": product.sku,
                    "available": format(available, "f"),
                    "requested": format(need, "f"),
                }
            )
    if shortages:
        names = ", ".join(row["name"] for row in shortages)
        raise StockError(f"{detail} Short at {warehouse.name}: {names}.", shortages)


def line_stock_qty(line):
    value = getattr(line, "stock_quantity", None)
    if value is None:
        return qty(line.quantity)
    return qty(value)


def to_stock_quantity(quantity, units_per_purchase):
    factor = qty(units_per_purchase or 1)
    if factor <= 0:
        raise StockError("Units per purchase must be greater than zero.")
    return qty(quantity * factor)


def totals_by_product(lines):
    totals = {}
    for line in lines:
        if not line.product_id:
            continue
        totals[line.product_id] = qty(totals.get(line.product_id, Decimal("0")) + line_stock_qty(line))
    return totals


def lock_warehouse_stock(warehouse_id, product_id):
    stock = lock_qs(WarehouseStock.objects.filter(warehouse_id=warehouse_id, product_id=product_id)).first()
    if stock:
        return stock
    WarehouseStock.objects.get_or_create(
        warehouse_id=warehouse_id,
        product_id=product_id,
        defaults={"quantity": Decimal("0")},
    )
    return lock_qs(WarehouseStock.objects.filter(warehouse_id=warehouse_id, product_id=product_id)).get()


def record_movement(
    *,
    product_id,
    direction,
    quantity,
    rate,
    source_type,
    warehouse,
    purchase_line=None,
    sales_line=None,
    note="",
):
    quantity = qty(quantity)
    rate = money(rate)
    if quantity < 0:
        raise StockError("Quantity cannot be negative.")
    if quantity == 0 and source_type != InventoryMovement.OPENING:
        raise StockError("Quantity must be greater than zero.")
    if warehouse is None:
        raise StockError("Choose a warehouse.")
    product = lock_qs(Product.objects.all()).get(pk=product_id)
    stock = lock_warehouse_stock(warehouse.id, product_id)
    if direction == InventoryMovement.OUT:
        if stock.quantity < quantity:
            raise StockError(
                f"Not enough stock at {warehouse.name}.",
                shortages=[
                    {
                        "product_id": product.id,
                        "name": product.name,
                        "sku": product.sku,
                        "available": format(stock.quantity, "f"),
                        "requested": format(quantity, "f"),
                    }
                ],
            )
        stock.quantity = qty(stock.quantity - quantity)
        product.quantity_on_hand = qty(product.quantity_on_hand - quantity)
    elif direction == InventoryMovement.IN:
        stock.quantity = qty(stock.quantity + quantity)
        product.quantity_on_hand = qty(product.quantity_on_hand + quantity)
    else:
        raise StockError("Unknown stock direction.")
    stock.save(update_fields=["quantity"])
    product.save(update_fields=["quantity_on_hand", "updated_at"])
    return InventoryMovement.objects.create(
        product=product,
        warehouse=warehouse,
        direction=direction,
        quantity=quantity,
        balance_after=product.quantity_on_hand,
        source_type=source_type,
        rate=rate,
        purchase_line=purchase_line,
        sales_line=sales_line,
        note=note,
    )


def record_opening(product, quantity, warehouse=None):
    warehouse = warehouse or get_default_warehouse()
    factor = qty(product.units_per_purchase or 1)
    rate = money(product.purchase_rate / factor) if factor else money(product.purchase_rate)
    record_movement(
        product_id=product.id,
        direction=InventoryMovement.IN,
        quantity=quantity,
        rate=rate,
        source_type=InventoryMovement.OPENING,
        warehouse=warehouse,
        note="Opening stock",
    )


def normalize_product_units(fields):
    unit = " ".join((fields.get("unit") or "pcs").split()) or "pcs"
    purchase_unit = " ".join((fields.get("purchase_unit") or "").split())
    factor = qty(fields.get("units_per_purchase") or 1)
    if factor <= 0:
        raise StockError("Units per purchase must be greater than zero.")
    if not purchase_unit or purchase_unit.lower() == unit.lower():
        purchase_unit = ""
        factor = Decimal("1.000")
    fields["unit"] = unit
    fields["purchase_unit"] = purchase_unit
    fields["units_per_purchase"] = factor
    return fields


@transaction.atomic
def create_product(**fields):
    opening = fields.pop("opening_quantity", Decimal("0"))
    warehouse_id = fields.pop("warehouse_id", None)
    fields.pop("quantity_on_hand", None)
    fields.pop("id", None)
    fields["sale_rate"] = money(fields["sale_rate"])
    fields["purchase_rate"] = money(fields["purchase_rate"])
    fields.pop("sku", None)
    fields.pop("reorder_level", None)
    fields = normalize_product_units(fields)
    fields["sku"] = allocate_number("product", "PRD")
    product = Product.objects.create(**fields)
    warehouse = resolve_warehouse(warehouse_id) if warehouse_id else get_default_warehouse()
    record_opening(product, opening, warehouse=warehouse)
    product.refresh_from_db()
    return product


@transaction.atomic
def create_warehouse(*, name, is_active=True, is_default=False):
    name = " ".join((name or "").split())
    if not name:
        raise StockError("Enter a warehouse name.")
    if Warehouse.objects.filter(name__iexact=name).exists():
        raise StockError("A warehouse with that name already exists.")
    if is_default:
        Warehouse.objects.filter(is_default=True).update(is_default=False)
    elif not Warehouse.objects.exists():
        is_default = True
    return Warehouse.objects.create(name=name, is_active=is_active, is_default=is_default)


@transaction.atomic
def update_warehouse(warehouse_id, *, name, is_active=True, is_default=False):
    warehouse = lock_qs(Warehouse.objects.all()).get(pk=warehouse_id)
    name = " ".join((name or "").split())
    if not name:
        raise StockError("Enter a warehouse name.")
    if Warehouse.objects.exclude(pk=warehouse.id).filter(name__iexact=name).exists():
        raise StockError("A warehouse with that name already exists.")
    if not is_active and warehouse.is_default:
        raise StockError("The default warehouse must stay active.")
    if is_default:
        Warehouse.objects.exclude(pk=warehouse.id).filter(is_default=True).update(is_default=False)
    elif warehouse.is_default and not is_default:
        raise StockError("Choose another default warehouse first.")
    warehouse.name = name
    warehouse.is_active = is_active
    warehouse.is_default = is_default
    warehouse.save(update_fields=["name", "is_active", "is_default", "updated_at"])
    return warehouse


@transaction.atomic
def delete_warehouse(warehouse_id):
    warehouse = lock_qs(Warehouse.objects.all()).get(pk=warehouse_id)
    if warehouse.is_default:
        raise StockError("The default warehouse cannot be deleted.")
    if WarehouseStock.objects.filter(warehouse=warehouse, quantity__gt=0).exists():
        raise StockError("This warehouse still has stock.")
    if InventoryMovement.objects.filter(warehouse=warehouse).exists():
        raise StockError("This warehouse is on the ledger and cannot be deleted.")
    if PurchaseInvoice.objects.filter(warehouse=warehouse).exists() or SalesInvoice.objects.filter(warehouse=warehouse).exists():
        raise StockError("This warehouse is used on invoices and cannot be deleted.")
    warehouse.delete()


@transaction.atomic
def delete_product(product_id):
    product = lock_qs(Product.objects.all()).get(pk=product_id)
    on_invoice = (
        PurchaseLine.objects.filter(product=product).exists()
        or SalesLine.objects.filter(product=product).exists()
    )
    if on_invoice:
        raise StockError("This product is on an invoice and cannot be deleted.")
    image_id = product.image_id
    InventoryMovement.objects.filter(product=product).delete()
    WarehouseStock.objects.filter(product=product).delete()
    product.delete()
    return image_id


def remove_product(product_id):
    image_id = delete_product(product_id)
    if image_id:
        delete_image(image_id)


def assert_party(party, allowed, message):
    if party.party_type not in allowed:
        raise StockError(message)


def line_tax(row, rate_attr, line_type):
    if rate_attr != "sale_rate" or line_type != "product":
        return Decimal("0")
    raw = row.get("tax_percent")
    if raw in (None, ""):
        return Decimal("0")
    tax = money(raw)
    if tax < 0 or tax > 100:
        raise StockError("Tax percent must be from 0 to 100.")
    return tax


def line_amount(quantity, rate, tax):
    return money(quantity * rate * (Decimal("100") + tax) / Decimal("100"))


def prepare_lines(rows, *, rate_attr, allow_inactive_ids=None):
    if not rows:
        raise StockError("Add at least one line.")
    allowed = set(allow_inactive_ids or [])
    prepared = []
    for row in rows:
        line_type = row.get("line_type") or "product"
        if line_type not in ("product", "service"):
            raise StockError("Choose a product or a service.")
        quantity = qty(row["quantity"])
        if quantity <= 0:
            raise StockError("Quantity must be greater than zero.")
        if line_type == "service":
            name = " ".join((row.get("name") or "").split())
            if not name:
                raise StockError("Enter a service name.")
            raw_rate = row.get("rate", None)
            if raw_rate is None:
                raise StockError("Enter a price for the service.")
            rate = money(raw_rate)
            if rate < 0:
                raise StockError("Rate cannot be negative.")
            prepared.append(
                {
                    "line_type": "service",
                    "product": None,
                    "name": name,
                    "sku": "",
                    "unit": "",
                    "quantity": quantity,
                    "stock_quantity": Decimal("0"),
                    "units_per_purchase": Decimal("1"),
                    "rate": rate,
                    "tax_percent": Decimal("0"),
                    "amount": line_amount(quantity, rate, Decimal("0")),
                }
            )
            continue
        if not row.get("product_id"):
            raise StockError("Choose a product on every product line.")
        try:
            product = Product.objects.get(pk=row.get("product_id"))
        except (Product.DoesNotExist, ValueError, TypeError):
            raise StockError("A selected product was not found.")
        if not product.is_active and product.id not in allowed:
            raise StockError(f"{product.name} is inactive and cannot be added.")
        raw_rate = row.get("rate", None)
        rate = money(getattr(product, rate_attr) if raw_rate is None else raw_rate)
        if rate < 0:
            raise StockError("Rate cannot be negative.")
        tax = line_tax(row, rate_attr, "product")
        if rate_attr == "purchase_rate":
            purchase_unit = product.resolved_purchase_unit()
            factor = qty(product.units_per_purchase or 1)
            if factor <= 0:
                raise StockError(f"{product.name}: units per purchase must be greater than zero.")
            stock_quantity = to_stock_quantity(quantity, factor)
            unit = purchase_unit
            units_per_purchase = factor
        else:
            stock_quantity = quantity
            unit = product.unit
            units_per_purchase = Decimal("1")
        prepared.append(
            {
                "line_type": "product",
                "product": product,
                "name": product.name,
                "sku": product.sku,
                "unit": unit,
                "quantity": quantity,
                "stock_quantity": stock_quantity,
                "units_per_purchase": units_per_purchase,
                "rate": rate,
                "tax_percent": tax,
                "amount": line_amount(quantity, rate, tax),
            }
        )
    return prepared


def apply_invoice_discount(invoice, subtotal, *, percent, amount, by):
    subtotal = money(subtotal)
    by = by if by in ("percent", "amount") else "percent"
    percent = money(percent or 0)
    amount = money(amount or 0)
    if percent < 0 or percent > 100:
        raise StockError("Discount percent must be from 0 to 100.")
    if amount < 0:
        raise StockError("Discount cannot be negative.")
    if by == "amount":
        if amount > subtotal:
            raise StockError("Discount cannot be more than the invoice total.")
        percent = money(amount * Decimal("100") / subtotal) if subtotal else Decimal("0.00")
        if subtotal == 0:
            amount = Decimal("0.00")
    else:
        amount = money(subtotal * percent / Decimal("100"))
    invoice.subtotal = subtotal
    invoice.discount_percent = percent
    invoice.discount_amount = amount
    invoice.discount_by = by
    invoice.total = money(subtotal - amount)


def write_lines(invoice, prepared, line_model, *, discount_percent=0, discount_amount=0, discount_by="percent"):
    total = Decimal("0")
    for row in prepared:
        fields = {
            "invoice": invoice,
            "line_type": row["line_type"],
            "product": row["product"],
            "product_name": row["name"],
            "sku": row["sku"],
            "unit": row["unit"],
            "quantity": row["quantity"],
            "stock_quantity": row["stock_quantity"],
            "rate": row["rate"],
            "amount": row["amount"],
        }
        if line_model is PurchaseLine:
            fields["units_per_purchase"] = row["units_per_purchase"]
        if line_model is SalesLine:
            fields["tax_percent"] = row["tax_percent"]
        line_model.objects.create(**fields)
        total += row["amount"]
    apply_invoice_discount(
        invoice,
        total,
        percent=discount_percent,
        amount=discount_amount,
        by=discount_by,
    )
    invoice.save(
        update_fields=[
            "subtotal",
            "discount_percent",
            "discount_amount",
            "discount_by",
            "total",
            "updated_at",
        ]
    )


def replace_lines(
    invoice,
    rows,
    *,
    rate_attr,
    line_model,
    discount_percent=0,
    discount_amount=0,
    discount_by="percent",
):
    prepared = prepare_lines(rows, rate_attr=rate_attr)
    try:
        invoice.lines.all().delete()
    except ProtectedError:
        raise StockError("These lines are already on the ledger and cannot be rewritten.")
    write_lines(
        invoice,
        prepared,
        line_model,
        discount_percent=discount_percent,
        discount_amount=discount_amount,
        discount_by=discount_by,
    )


def _sum_qty(pairs):
    totals = {}
    for product_id, quantity in pairs:
        totals[product_id] = qty(totals.get(product_id, Decimal("0")) + quantity)
    return totals


def adjust_posted_lines(
    invoice,
    rows,
    *,
    rate_attr,
    line_model,
    inward,
    discount_percent=0,
    discount_amount=0,
    discount_by="percent",
):
    old_lines = list(invoice.lines.all())
    old_totals = _sum_qty((line.product_id, line_stock_qty(line)) for line in old_lines if line.product_id)
    prepared = prepare_lines(rows, rate_attr=rate_attr, allow_inactive_ids=old_totals.keys())
    new_totals = _sum_qty(
        (row["product"].id, row["stock_quantity"]) for row in prepared if row["product"] is not None
    )
    product_ids = set(old_totals) | set(new_totals)
    lock_products(product_ids)
    note = "Purchase edited" if inward else "Sale edited"
    for product_id in sorted(product_ids):
        delta = qty(new_totals.get(product_id, Decimal("0")) - old_totals.get(product_id, Decimal("0")))
        if delta == 0:
            continue
        increasing = delta > 0
        if inward:
            direction = InventoryMovement.IN if increasing else InventoryMovement.OUT
            source_type = InventoryMovement.PURCHASE if increasing else InventoryMovement.REVERSAL
        else:
            direction = InventoryMovement.OUT if increasing else InventoryMovement.IN
            source_type = InventoryMovement.SALE if increasing else InventoryMovement.REVERSAL
        record_movement(
            product_id=product_id,
            direction=direction,
            quantity=abs(delta),
            rate=Decimal("0"),
            source_type=source_type,
            warehouse=invoice.warehouse,
            note=note,
        )
    if inward:
        InventoryMovement.objects.filter(purchase_line__invoice=invoice).update(purchase_line=None)
    else:
        InventoryMovement.objects.filter(sales_line__invoice=invoice).update(sales_line=None)
    invoice.lines.all().delete()
    write_lines(
        invoice,
        prepared,
        line_model,
        discount_percent=discount_percent,
        discount_amount=discount_amount,
        discount_by=discount_by,
    )


def _create_invoice(
    model,
    *,
    prefix,
    sequence_key,
    party,
    warehouse,
    allowed_types,
    party_message,
    date,
    notes,
    lines,
    rate_attr,
    line_model,
    discount_percent=0,
    discount_amount=0,
    discount_by="percent",
):
    assert_party(party, allowed_types, party_message)
    number = allocate_number(sequence_key, prefix)
    invoice = model.objects.create(
        number=number,
        date=date,
        party=party,
        warehouse=warehouse,
        notes=(notes or "").strip(),
        status=model.DRAFT,
        subtotal=Decimal("0"),
        total=Decimal("0"),
    )
    replace_lines(
        invoice,
        lines,
        rate_attr=rate_attr,
        line_model=line_model,
        discount_percent=discount_percent,
        discount_amount=discount_amount,
        discount_by=discount_by,
    )
    return invoice


def _update_invoice(
    model,
    invoice_id,
    *,
    party,
    warehouse,
    allowed_types,
    party_message,
    date,
    notes,
    lines,
    rate_attr,
    line_model,
    discount_percent=0,
    discount_amount=0,
    discount_by="percent",
):
    invoice = lock_qs(model.objects.all()).get(pk=invoice_id)
    if invoice.status == model.CANCELLED:
        raise StockError("Cancelled invoices stay as they were. Create a new invoice.")
    assert_party(party, allowed_types, party_message)
    if invoice.status == model.CONFIRMED and invoice.warehouse_id != warehouse.id:
        raise StockError("Warehouse cannot be changed on a confirmed invoice.")
    invoice.party = party
    invoice.warehouse = warehouse
    invoice.date = date
    invoice.notes = (notes or "").strip()
    invoice.save(update_fields=["party", "warehouse", "date", "notes", "updated_at"])
    if invoice.status == model.CONFIRMED:
        adjust_posted_lines(
            invoice,
            lines,
            rate_attr=rate_attr,
            line_model=line_model,
            inward=line_model is PurchaseLine,
            discount_percent=discount_percent,
            discount_amount=discount_amount,
            discount_by=discount_by,
        )
    else:
        replace_lines(
            invoice,
            lines,
            rate_attr=rate_attr,
            line_model=line_model,
            discount_percent=discount_percent,
            discount_amount=discount_amount,
            discount_by=discount_by,
        )
    return invoice


def _apply(invoice, *, direction, source_type, note, link_field, check_stock, stock_message):
    lines = list(invoice.lines.select_related("product").order_by("id"))
    if not lines:
        raise StockError("Add at least one line before confirming.")
    if not invoice.warehouse_id:
        raise StockError("Choose a warehouse.")
    warehouse = invoice.warehouse
    stock_lines = [line for line in lines if line.product_id]
    locked = lock_products(line.product_id for line in stock_lines)
    if source_type != InventoryMovement.REVERSAL:
        for line in stock_lines:
            product = locked[line.product_id]
            if not product.is_active:
                raise StockError(f"{product.name} is inactive and cannot be added.")
    if check_stock:
        ensure_stock(locked, totals_by_product(stock_lines), stock_message, warehouse)
    for line in stock_lines:
        kwargs = {
            "product_id": line.product_id,
            "direction": direction,
            "quantity": line_stock_qty(line),
            "rate": line.rate,
            "source_type": source_type,
            "warehouse": warehouse,
            "note": note,
        }
        kwargs[link_field] = line
        record_movement(**kwargs)


def _confirm(model, invoice_id, **kwargs):
    invoice = lock_qs(model.objects.all()).get(pk=invoice_id)
    if invoice.status != model.DRAFT:
        raise StockError("Only a draft can be confirmed.")
    _apply(invoice, **kwargs)
    invoice.status = model.CONFIRMED
    invoice.confirmed_at = timezone.now()
    invoice.save(update_fields=["status", "confirmed_at", "updated_at"])
    return invoice


def _cancel(model, invoice_id, **kwargs):
    invoice = lock_qs(model.objects.all()).get(pk=invoice_id)
    if invoice.status != model.CONFIRMED:
        raise StockError("Only a confirmed invoice can be cancelled.")
    _apply(invoice, **kwargs)
    invoice.status = model.CANCELLED
    invoice.cancelled_at = timezone.now()
    invoice.save(update_fields=["status", "cancelled_at", "updated_at"])
    return invoice


def _delete_invoice(model, invoice_id, reverse):
    invoice = lock_qs(model.objects.all()).get(pk=invoice_id)
    if invoice.status == model.CONFIRMED:
        _apply(invoice, **reverse)
    link_field = "purchase_line" if model is PurchaseInvoice else "sales_line"
    InventoryMovement.objects.filter(**{f"{link_field}__invoice": invoice}).update(**{link_field: None})
    try:
        invoice.delete()
    except ProtectedError:
        raise StockError("This invoice is on the ledger and cannot be deleted.")


@transaction.atomic
def create_purchase(*, party, warehouse, date, notes, lines, discount_percent=0, discount_amount=0, discount_by="percent"):
    return _create_invoice(
        PurchaseInvoice,
        prefix="PUR",
        sequence_key="purchase",
        party=party,
        warehouse=warehouse,
        allowed_types=SUPPLIER_TYPES,
        party_message="Choose a supplier for a purchase.",
        date=date,
        notes=notes,
        lines=lines,
        rate_attr="purchase_rate",
        line_model=PurchaseLine,
        discount_percent=discount_percent,
        discount_amount=discount_amount,
        discount_by=discount_by,
    )


@transaction.atomic
def update_purchase(invoice_id, *, party, warehouse, date, notes, lines, discount_percent=0, discount_amount=0, discount_by="percent"):
    return _update_invoice(
        PurchaseInvoice,
        invoice_id,
        party=party,
        warehouse=warehouse,
        allowed_types=SUPPLIER_TYPES,
        party_message="Choose a supplier for a purchase.",
        date=date,
        notes=notes,
        lines=lines,
        rate_attr="purchase_rate",
        line_model=PurchaseLine,
        discount_percent=discount_percent,
        discount_amount=discount_amount,
        discount_by=discount_by,
    )


@transaction.atomic
def confirm_purchase(invoice_id):
    return _confirm(
        PurchaseInvoice,
        invoice_id,
        direction=InventoryMovement.IN,
        source_type=InventoryMovement.PURCHASE,
        note="Purchase",
        link_field="purchase_line",
        check_stock=False,
        stock_message="",
    )


@transaction.atomic
def cancel_purchase(invoice_id):
    return _cancel(
        PurchaseInvoice,
        invoice_id,
        direction=InventoryMovement.OUT,
        source_type=InventoryMovement.REVERSAL,
        note="Purchase cancelled",
        link_field="purchase_line",
        check_stock=True,
        stock_message="Not enough stock to cancel this purchase. Some of it has already been sold.",
    )


@transaction.atomic
def delete_purchase(invoice_id):
    _delete_invoice(
        PurchaseInvoice,
        invoice_id,
        reverse={
            "direction": InventoryMovement.OUT,
            "source_type": InventoryMovement.REVERSAL,
            "note": "Purchase deleted",
            "link_field": "purchase_line",
            "check_stock": True,
            "stock_message": "Not enough stock to delete this purchase. Some of it has already been sold.",
        },
    )


@transaction.atomic
def create_sale(*, party, warehouse, date, notes, lines, discount_percent=0, discount_amount=0, discount_by="percent"):
    return _create_invoice(
        SalesInvoice,
        prefix="SAL",
        sequence_key="sale",
        party=party,
        warehouse=warehouse,
        allowed_types=CUSTOMER_TYPES,
        party_message="Choose a customer for a sale.",
        date=date,
        notes=notes,
        lines=lines,
        rate_attr="sale_rate",
        line_model=SalesLine,
        discount_percent=discount_percent,
        discount_amount=discount_amount,
        discount_by=discount_by,
    )


@transaction.atomic
def update_sale(invoice_id, *, party, warehouse, date, notes, lines, discount_percent=0, discount_amount=0, discount_by="percent"):
    return _update_invoice(
        SalesInvoice,
        invoice_id,
        party=party,
        warehouse=warehouse,
        allowed_types=CUSTOMER_TYPES,
        party_message="Choose a customer for a sale.",
        date=date,
        notes=notes,
        lines=lines,
        rate_attr="sale_rate",
        line_model=SalesLine,
        discount_percent=discount_percent,
        discount_amount=discount_amount,
        discount_by=discount_by,
    )


@transaction.atomic
def confirm_sale(invoice_id):
    return _confirm(
        SalesInvoice,
        invoice_id,
        direction=InventoryMovement.OUT,
        source_type=InventoryMovement.SALE,
        note="Sale",
        link_field="sales_line",
        check_stock=True,
        stock_message="Not enough stock to confirm this sale.",
    )


@transaction.atomic
def cancel_sale(invoice_id):
    return _cancel(
        SalesInvoice,
        invoice_id,
        direction=InventoryMovement.IN,
        source_type=InventoryMovement.REVERSAL,
        note="Sale cancelled",
        link_field="sales_line",
        check_stock=False,
        stock_message="",
    )


@transaction.atomic
def delete_sale(invoice_id):
    _delete_invoice(
        SalesInvoice,
        invoice_id,
        reverse={
            "direction": InventoryMovement.IN,
            "source_type": InventoryMovement.REVERSAL,
            "note": "Sale deleted",
            "link_field": "sales_line",
            "check_stock": False,
            "stock_message": "",
        },
    )
