from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from bson.decimal128 import Decimal128
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError

from app.schemas import Product, ProductCreate, ProductUpdate


class ProductNotFound(Exception):
    pass


class CreationError(Exception):
    pass


class ProductRepository:
    def __init__(self, collection):
        self.collection = collection

    @staticmethod
    def from_document(document):
        return Product(
            id=document["_id"],
            name=document["name"],
            price=document["price"].to_decimal(),
            created_at=document["created_at"],
            updated_at=document["updated_at"],
        )

    async def insert(self, product):
        document = product.model_dump(exclude={"id", "price"})
        document.update(_id=str(product.id), price=Decimal128(product.price))
        await self.collection.insert_one(document)

    async def list(self, minimum, maximum):
        bounds = {}
        if minimum is not None:
            bounds["$gt"] = Decimal128(minimum)
        if maximum is not None:
            bounds["$lt"] = Decimal128(maximum)
        query = {"price": bounds} if bounds else {}
        cursor = self.collection.find(query).sort([("created_at", 1), ("_id", 1)])
        return [self.from_document(doc) async for doc in cursor]

    async def get(self, product_id):
        document = await self.collection.find_one({"_id": str(product_id)})
        return self.from_document(document) if document is not None else None

    async def update(self, product_id, changes):
        changes = changes.copy()
        if "price" in changes:
            changes["price"] = Decimal128(changes["price"])
        document = await self.collection.find_one_and_update(
            {"_id": str(product_id)}, {"$set": changes}, return_document=ReturnDocument.AFTER
        )
        return self.from_document(document) if document is not None else None

    async def delete(self, product_id):
        result = await self.collection.delete_one({"_id": str(product_id)})
        return result.deleted_count == 1


class ProductService:
    def __init__(self, repository):
        self.repository = repository

    async def create(self, data: ProductCreate):
        now = datetime.now(timezone.utc)
        now = now.replace(microsecond=now.microsecond // 1000 * 1000)
        product = Product(id=uuid4(), created_at=now, updated_at=now, **data.model_dump())
        try:
            await self.repository.insert(product)
        except PyMongoError as error:
            raise CreationError("Não foi possível cadastrar o produto.") from error
        return product

    async def list(self, minimum: Decimal | None, maximum: Decimal | None):
        return await self.repository.list(minimum, maximum)

    async def get(self, product_id: UUID):
        return self.require_product(await self.repository.get(product_id))

    async def update(self, product_id: UUID, data: ProductUpdate):
        changes = data.model_dump(exclude_unset=True)
        if "updated_at" not in changes:
            changes["updated_at"] = datetime.now(timezone.utc)
        return self.require_product(await self.repository.update(product_id, changes))

    async def delete(self, product_id: UUID):
        if not await self.repository.delete(product_id):
            raise ProductNotFound("Produto não encontrado.")

    @staticmethod
    def require_product(product: Product | None):
        if product is None:
            raise ProductNotFound("Produto não encontrado.")
        return product
