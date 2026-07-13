from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsAdminRole
from apps.audit.services import record
from apps.catalog.models import DrinkCategory, Price, Product

from .serializers import (
    AdminCategorySerializer,
    AdminPriceCreateSerializer,
    AdminPriceSerializer,
    AdminProductSerializer,
    CategorySerializer,
    ProductSerializer,
)


def _client_ip(request):
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class CategoryListView(ListAPIView):
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated]
    queryset = DrinkCategory.objects.filter(is_active=True)


class ProductListView(ListAPIView):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = (
            Product.objects.filter(is_active=True)
            .select_related("category")
            .prefetch_related("prices")
        )
        category = self.request.query_params.get("category")
        if category:
            qs = qs.filter(category_id=category)
        role = self.request.query_params.get("role")
        if role:
            qs = qs.filter(role=role)
        return qs


# --- Admin CRUD ---------------------------------------------------------------


class AdminCategoryListView(APIView):
    """List all categories (incl. inactive) and create new ones."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = DrinkCategory.objects.all()
        return Response(AdminCategorySerializer(qs, many=True).data)

    @transaction.atomic
    def post(self, request):
        ser = AdminCategorySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        category = ser.save()
        record(
            action="catalog.category.create",
            actor=request.user,
            entity=category,
            after=AdminCategorySerializer(category).data,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(AdminCategorySerializer(category).data, status=201)


class AdminCategoryDetailView(APIView):
    """Update or delete a single category."""

    permission_classes = [IsAdminRole]

    @transaction.atomic
    def patch(self, request, pk):
        category = get_object_or_404(DrinkCategory, pk=pk)
        before = AdminCategorySerializer(category).data
        ser = AdminCategorySerializer(category, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        category = ser.save()
        record(
            action="catalog.category.update",
            actor=request.user,
            entity=category,
            before=before,
            after=AdminCategorySerializer(category).data,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(AdminCategorySerializer(category).data)

    @transaction.atomic
    def delete(self, request, pk):
        category = get_object_or_404(DrinkCategory, pk=pk)
        before = AdminCategorySerializer(category).data
        record(
            action="catalog.category.delete",
            actor=request.user,
            entity=category,
            before=before,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        category.delete()
        return Response(status=204)


class AdminProductListView(APIView):
    """List all products (incl. inactive) and create new ones."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        qs = Product.objects.all().select_related("category")
        return Response(AdminProductSerializer(qs, many=True).data)

    @transaction.atomic
    def post(self, request):
        ser = AdminProductSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        product = ser.save()
        record(
            action="catalog.product.create",
            actor=request.user,
            entity=product,
            after=AdminProductSerializer(product).data,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(AdminProductSerializer(product).data, status=201)


class AdminProductDetailView(APIView):
    """Update or delete a single product."""

    permission_classes = [IsAdminRole]

    @transaction.atomic
    def patch(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        before = AdminProductSerializer(product).data
        ser = AdminProductSerializer(product, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        product = ser.save()
        record(
            action="catalog.product.update",
            actor=request.user,
            entity=product,
            before=before,
            after=AdminProductSerializer(product).data,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(AdminProductSerializer(product).data)

    @transaction.atomic
    def delete(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        before = AdminProductSerializer(product).data
        record(
            action="catalog.product.delete",
            actor=request.user,
            entity=product,
            before=before,
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        product.delete()
        return Response(status=204)


class AdminProductPriceView(APIView):
    """Price history for a product, and creation of a new (current) price.

    Creating a new price closes any still-open price by stamping its valid_to
    to now, then opens a new row with valid_from=now.
    """

    permission_classes = [IsAdminRole]

    def get(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        prices = product.prices.all()
        return Response(AdminPriceSerializer(prices, many=True).data)

    @transaction.atomic
    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        ser = AdminPriceCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        now = timezone.now()
        closed = product.prices.filter(valid_to__isnull=True).update(valid_to=now)
        price = Price.objects.create(
            product=product,
            amount=ser.validated_data["amount"],
            valid_from=now,
        )
        record(
            action="catalog.price.create",
            actor=request.user,
            entity=price,
            after={
                "product": str(product.pk),
                "amount": str(price.amount),
                "valid_from": price.valid_from.isoformat(),
                "closed_previous": closed,
            },
            ip_address=_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response(AdminPriceSerializer(price).data, status=201)
