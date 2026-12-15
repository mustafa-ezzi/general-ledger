from datetime import timedelta
from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from inventory.models import InventoryMovement
from inventory.serializers import MovementSerializer
from inventory.services import money
from products.models import Product
from products.serializers import ProductSerializer
from purchases.models import PurchaseInvoice, PurchaseLine
from sales.models import SalesInvoice, SalesLine


class MovementViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MovementSerializer

    def list(self, request, *args, **kwargs):
        for key in ("date_from", "date_to"):
            value = request.query_params.get(key)
            if value and parse_date(value) is None:
                return Response({"detail": "Use dates as YYYY-MM-DD."}, status=400)
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        qs = InventoryMovement.objects.select_related(
            "product",
            "warehouse",
            "purchase_line__invoice",
            "sales_line__invoice",
        )
        params = self.request.query_params
        product = params.get("product")
        if product:
            if not str(product).isdigit():
                return qs.none()
            qs = qs.filter(product_id=product)
        warehouse = params.get("warehouse")
        if warehouse:
            if not str(warehouse).isdigit():
                return qs.none()
            qs = qs.filter(warehouse_id=warehouse)
        source = params.get("source_type")
        if source:
            qs = qs.filter(source_type=source)
        date_from = params.get("date_from")
        if date_from and parse_date(date_from):
            qs = qs.filter(occurred_at__date__gte=parse_date(date_from))
        date_to = params.get("date_to")
        if date_to and parse_date(date_to):
            qs = qs.filter(occurred_at__date__lte=parse_date(date_to))
        search = (params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                Q(product__name__icontains=search)
                | Q(product__sku__icontains=search)
                | Q(purchase_line__invoice__number__icontains=search)
                | Q(sales_line__invoice__number__icontains=search)
                | Q(note__icontains=search)
            )
        return qs


def unit_costs(product_ids):
    costs = {}
    products = {row.id: row for row in Product.objects.filter(id__in=product_ids)}
    for product_id in product_ids:
        opening_qty = Decimal("0")
        opening_value = Decimal("0")
        openings = InventoryMovement.objects.filter(
            product_id=product_id,
            source_type=InventoryMovement.OPENING,
            direction=InventoryMovement.IN,
        )
        for row in openings:
            opening_qty += row.quantity
            opening_value += row.quantity * row.rate
        purchased_qty = Decimal("0")
        purchased_value = Decimal("0")
        purchased_lines = PurchaseLine.objects.filter(
            product_id=product_id,
            invoice__status=PurchaseInvoice.CONFIRMED,
        ).select_related("invoice")
        for line in purchased_lines:
            stock_qty = line.stock_quantity if line.stock_quantity else line.quantity
            purchased_qty += stock_qty
            subtotal = line.invoice.subtotal or Decimal("0")
            discount = line.invoice.discount_amount or Decimal("0")
            if subtotal > 0 and discount > 0:
                purchased_value += line.amount * (subtotal - discount) / subtotal
            else:
                purchased_value += line.amount
        total_qty = opening_qty + purchased_qty
        total_value = opening_value + purchased_value
        product = products[product_id]
        if total_qty > 0:
            costs[product_id] = total_value / total_qty
        else:
            factor = product.units_per_purchase or Decimal("1")
            costs[product_id] = product.purchase_rate / factor if factor else product.purchase_rate
    return costs


def period_figures(start, end):
    sales = SalesInvoice.objects.filter(status=SalesInvoice.CONFIRMED, date__lte=end)
    purchases = PurchaseInvoice.objects.filter(status=PurchaseInvoice.CONFIRMED, date__lte=end)
    if start is not None:
        sales = sales.filter(date__gte=start)
        purchases = purchases.filter(date__gte=start)
    sales_total = sales.aggregate(total=Sum("total"))["total"] or Decimal("0")
    purchase_total = purchases.aggregate(total=Sum("total"))["total"] or Decimal("0")
    sold = list(
        SalesLine.objects.filter(invoice__in=sales, product__isnull=False).only(
            "product_id", "quantity", "rate", "invoice_id"
        )
    )
    service_rows = (
        SalesLine.objects.filter(invoice__in=sales, product__isnull=True)
        .values("invoice_id")
        .annotate(total=Sum("amount"))
    )
    costs = unit_costs({line.product_id for line in sold})
    cost = sum((line.quantity * costs[line.product_id] for line in sold), Decimal("0"))
    goods_by_invoice = {}
    for line in sold:
        goods_by_invoice[line.invoice_id] = goods_by_invoice.get(line.invoice_id, Decimal("0")) + (
            line.quantity * line.rate
        )
    for row in service_rows:
        goods_by_invoice[row["invoice_id"]] = goods_by_invoice.get(row["invoice_id"], Decimal("0")) + (
            row["total"] or Decimal("0")
        )
    pretax = Decimal("0")
    for invoice in SalesInvoice.objects.filter(id__in=goods_by_invoice).only("id", "subtotal", "discount_amount"):
        goods = goods_by_invoice[invoice.id]
        subtotal = invoice.subtotal or Decimal("0")
        discount = invoice.discount_amount or Decimal("0")
        if subtotal > 0 and discount > 0:
            goods -= discount * goods / subtotal
        pretax += goods
    return {
        "sales": money(sales_total),
        "purchases": money(purchase_total),
        "revenue": money(pretax),
        "cogs": money(cost),
        "profit": money(pretax - cost),
    }


class DashboardView(APIView):
    def get(self, request):
        today = timezone.localdate()
        products = list(Product.objects.all())
        stock_value = Decimal("0")
        in_stock = 0
        low = []
        active_count = 0
        for product in products:
            stock_value += money(product.quantity_on_hand * product.sale_rate)
            if product.quantity_on_hand > 0:
                in_stock += 1
            if not product.is_active:
                continue
            active_count += 1
            if product.quantity_on_hand <= 0:
                low.append(product)
        low.sort(key=lambda item: (item.quantity_on_hand, item.name))
        periods = {
            "today": period_figures(today, today),
            "week": period_figures(today - timedelta(days=today.weekday()), today),
            "month": period_figures(today.replace(day=1), today),
            "all": period_figures(None, today),
        }
        recent = InventoryMovement.objects.select_related(
            "product",
            "purchase_line__invoice",
            "sales_line__invoice",
        ).order_by("-occurred_at", "-id")[:8]
        start = today - timedelta(days=13)
        sales_by_day = {
            row["date"]: row["total"]
            for row in SalesInvoice.objects.filter(
                status=SalesInvoice.CONFIRMED, date__gte=start, date__lte=today
            )
            .values("date")
            .annotate(total=Sum("total"))
        }
        purchases_by_day = {
            row["date"]: row["total"]
            for row in PurchaseInvoice.objects.filter(
                status=PurchaseInvoice.CONFIRMED, date__gte=start, date__lte=today
            )
            .values("date")
            .annotate(total=Sum("total"))
        }
        trend = []
        for offset in range(13, -1, -1):
            day = today - timedelta(days=offset)
            trend.append(
                {
                    "date": day.isoformat(),
                    "sales": money(sales_by_day.get(day, 0)),
                    "purchases": money(purchases_by_day.get(day, 0)),
                }
            )
        stock_bars = []
        for product in products:
            value = money(product.quantity_on_hand * product.sale_rate)
            if value <= 0:
                continue
            stock_bars.append({"name": product.name, "value": value})
        stock_bars.sort(key=lambda item: item["value"], reverse=True)
        return Response(
            {
                "active_products": active_count,
                "in_stock": in_stock,
                "low_stock": len(low),
                "stock_value": money(stock_value),
                "sales_today": periods["today"]["sales"],
                "purchases_today": periods["today"]["purchases"],
                "periods": periods,
                "low_products": ProductSerializer(low[:6], many=True).data,
                "recent_movements": MovementSerializer(recent, many=True).data,
                "trend": trend,
                "stock_bars": stock_bars[:8],
            }
        )
