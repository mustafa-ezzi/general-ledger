from django.db.models import Q
from django.http import Http404
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from inventory.services import StockError, get_default_warehouse, resolve_warehouse, stock_error_body
from parties.models import Party


def build_invoice_viewset(
    *,
    model,
    read_serializer,
    write_serializer,
    create_invoice,
    update_invoice,
    confirm_invoice,
    cancel_invoice,
    delete_invoice,
):
    class InvoiceViewSet(viewsets.ModelViewSet):
        serializer_class = read_serializer
        http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

        def get_queryset(self):
            qs = model.objects.select_related("party", "warehouse").prefetch_related("lines")
            status_value = self.request.query_params.get("status")
            if status_value in ("draft", "confirmed", "cancelled"):
                qs = qs.filter(status=status_value)
            search = (self.request.query_params.get("search") or "").strip()
            if search:
                qs = qs.filter(Q(number__icontains=search) | Q(party__name__icontains=search))
            return qs

        def create(self, request, *args, **kwargs):
            return self._save(request, None)

        def update(self, request, *args, **kwargs):
            return self._save(request, self.get_object())

        def partial_update(self, request, *args, **kwargs):
            return self.update(request, *args, **kwargs)

        def destroy(self, request, *args, **kwargs):
            invoice = self.get_object()
            try:
                delete_invoice(invoice.id)
            except StockError as exc:
                return Response(stock_error_body(exc), status=400)
            return Response(status=204)

        def _save(self, request, instance):
            serializer = write_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            data = serializer.validated_data
            try:
                party = Party.objects.get(pk=data["party_id"])
            except Party.DoesNotExist:
                return Response({"detail": "That customer or supplier was not found."}, status=400)
            lines = [
                {
                    "line_type": row.get("line_type") or "product",
                    "product_id": row.get("product_id"),
                    "name": row.get("name") or "",
                    "quantity": row["quantity"],
                    "rate": row.get("rate"),
                    "tax_percent": row.get("tax_percent"),
                }
                for row in data["lines"]
            ]
            try:
                warehouse_id = data.get("warehouse_id") or get_default_warehouse().id
                warehouse = resolve_warehouse(
                    warehouse_id,
                    allow_inactive=bool(instance and instance.status == model.CONFIRMED),
                )
                discount = {
                    "discount_percent": data.get("discount_percent") or 0,
                    "discount_amount": data.get("discount_amount") or 0,
                    "discount_by": data.get("discount_by") or "percent",
                }
                if instance is None:
                    invoice = create_invoice(
                        party=party,
                        warehouse=warehouse,
                        date=data["date"],
                        notes=data.get("notes", ""),
                        lines=lines,
                        **discount,
                    )
                    status_code = 201
                else:
                    invoice = update_invoice(
                        instance.id,
                        party=party,
                        warehouse=warehouse,
                        date=data["date"],
                        notes=data.get("notes", ""),
                        lines=lines,
                        **discount,
                    )
                    status_code = 200
            except StockError as exc:
                return Response(stock_error_body(exc), status=400)
            invoice = self.get_queryset().get(pk=invoice.id)
            return Response(read_serializer(invoice).data, status=status_code)

        @action(detail=True, methods=["post"])
        def confirm(self, request, pk=None):
            current = self.get_object()
            try:
                updated = confirm_invoice(current.id)
            except StockError as exc:
                return Response(stock_error_body(exc), status=400)
            except model.DoesNotExist as exc:
                raise Http404 from exc
            updated = self.get_queryset().get(pk=updated.id)
            return Response(read_serializer(updated).data)

        @action(detail=True, methods=["post"])
        def cancel(self, request, pk=None):
            current = self.get_object()
            try:
                updated = cancel_invoice(current.id)
            except StockError as exc:
                return Response(stock_error_body(exc), status=400)
            except model.DoesNotExist as exc:
                raise Http404 from exc
            updated = self.get_queryset().get(pk=updated.id)
            return Response(read_serializer(updated).data)

    InvoiceViewSet.__name__ = f"{model.__name__}ViewSet"
    return InvoiceViewSet
