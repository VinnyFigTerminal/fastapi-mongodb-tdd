from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from pydantic import ValidationError
from pymongo.errors import PyMongoError

from app.products import CreationError, ProductNotFound, ProductService
from app.schemas import Product, ProductCreate, ProductUpdate

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_price_must_be_positive_with_two_decimal_places():
    for price in ("0", "-0.01", "1.234"):
        with pytest.raises(ValidationError):
            ProductCreate(name="Produto", price=price)


def test_patch_requires_at_least_one_non_null_field():
    for body in ({}, {"price": None}):
        with pytest.raises(ValidationError):
            ProductUpdate(**body)


async def test_failed_insert_becomes_creation_error():
    repository = AsyncMock()
    repository.insert.side_effect = PyMongoError("internal database failure")
    with pytest.raises(CreationError, match="Não foi possível"):
        await ProductService(repository).create(ProductCreate(name="Produto", price="12.50"))


async def test_patch_raises_not_found_and_sets_current_timestamp():
    repository = AsyncMock()
    repository.update.return_value = None
    product_id = uuid4()
    before = datetime.now(timezone.utc)

    with pytest.raises(ProductNotFound):
        await ProductService(repository).update(product_id, ProductUpdate(price="25.30"))

    args = repository.update.await_args.args
    assert args[0] == product_id
    assert args[1]["price"] == Decimal("25.30")
    assert before <= args[1]["updated_at"] <= datetime.now(timezone.utc)


async def test_patch_preserves_explicit_timestamp():
    repository = AsyncMock()
    instante = datetime(2026, 1, 1, tzinfo=timezone.utc)
    product = Product(id=uuid4(), name="Novo nome", price="12.50", created_at=instante, updated_at=instante)
    repository.update.return_value = product
    result = await ProductService(repository).update(
        product.id, ProductUpdate(name="Novo nome", updated_at=instante)
    )
    assert result == product
    assert repository.update.await_args.args[1]["updated_at"] == instante
