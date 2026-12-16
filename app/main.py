from contextlib import asynccontextmanager
from decimal import Decimal
import os
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pymongo import AsyncMongoClient

from app.products import CreationError, ProductNotFound, ProductRepository, ProductService
from app.schemas import Product, ProductCreate, ProductUpdate

PriceFilter = Annotated[Decimal | None, Query(ge=0, max_digits=12, decimal_places=2)]


def product_service(request: Request) -> ProductService:
    return request.app.state.products


Service = Annotated[ProductService, Depends(product_service)]


def create_app(mongo_uri=None, database=None):
    uri = mongo_uri or os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
    db_name = database or os.getenv("MONGO_DB", "store")

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        async with AsyncMongoClient(uri, tz_aware=True, serverSelectionTimeoutMS=5000) as mongo:
            await mongo.admin.command("ping")
            application.state.products = ProductService(ProductRepository(mongo[db_name].products))
            yield

    application = FastAPI(title="Store API", lifespan=lifespan)

    @application.exception_handler(ProductNotFound)
    async def not_found(_: Request, error: ProductNotFound):
        return JSONResponse(status_code=404, content={"detail": str(error)})

    @application.exception_handler(CreationError)
    async def creation_failure(_: Request, error: CreationError):
        return JSONResponse(status_code=500, content={"detail": str(error)})

    @application.post("/products", status_code=201, response_model=Product)
    async def create(data: ProductCreate, service: Service):
        return await service.create(data)

    @application.get("/products", response_model=list[Product])
    async def list_products(service: Service, price_gt: PriceFilter = None, price_lt: PriceFilter = None):
        if price_gt is not None and price_lt is not None and price_gt >= price_lt:
            raise HTTPException(422, "price_gt deve ser menor que price_lt.")
        return await service.list(price_gt, price_lt)

    @application.get("/products/{product_id}", response_model=Product)
    async def get(product_id: UUID, service: Service):
        return await service.get(product_id)

    @application.patch("/products/{product_id}", response_model=Product)
    async def update(product_id: UUID, data: ProductUpdate, service: Service):
        return await service.update(product_id, data)

    @application.delete("/products/{product_id}", status_code=204)
    async def delete(product_id: UUID, service: Service):
        await service.delete(product_id)
        return Response(status_code=204)

    return application


app = create_app()
