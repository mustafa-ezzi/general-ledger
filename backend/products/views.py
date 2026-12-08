from django.db import IntegrityError
from django.db.models import Q
from rest_framework import viewsets
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from inventory.services import StockError, remove_product, stock_error_body
from products.images import ImageStorageError, upload_image
from products.models import Product
from products.serializers import ProductSerializer


class ProductViewSet(viewsets.ModelViewSet):
    serializer_class = ProductSerializer

    def get_queryset(self):
        qs = Product.objects.all()
        active = self.request.query_params.get("active")
        if active in ("1", "true", "True"):
            qs = qs.filter(is_active=True)
        search = (self.request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(sku__icontains=search)
                | Q(brand__icontains=search)
                | Q(size__icontains=search)
            )
        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            self.perform_create(serializer)
        except StockError as exc:
            return Response(stock_error_body(exc), status=400)
        except IntegrityError:
            return Response({"detail": "A product with this code already exists."}, status=400)
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=201, headers=headers)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        try:
            self.perform_update(serializer)
        except StockError as exc:
            return Response(stock_error_body(exc), status=400)
        except IntegrityError:
            return Response({"detail": "A product with this code already exists."}, status=400)
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        product = self.get_object()
        try:
            remove_product(product.id)
        except StockError as exc:
            return Response(stock_error_body(exc), status=400)
        return Response(status=204)


class ProductImageUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        upload = request.FILES.get("file")
        if upload is None:
            return Response({"detail": "Choose a picture."}, status=400)
        try:
            stored = upload_image(upload.read())
        except ImageStorageError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(stored, status=201)
