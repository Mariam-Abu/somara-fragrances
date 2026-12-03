from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Product
from app.schemas import ProductOut

router = APIRouter(prefix="/products", tags=["Products"])

@router.get("", response_model=list[ProductOut])
def list_products(
    search: str | None = Query(default=None, max_length=120),
    family: str | None = Query(default=None, max_length=80),
    sort: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|name)$"),
    db: Session = Depends(get_db),
):
    query = db.query(Product).filter(Product.is_active.is_(True))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            Product.name.ilike(term)
            | Product.description.ilike(term)
            | Product.top_notes.ilike(term)
            | Product.heart_notes.ilike(term)
            | Product.base_notes.ilike(term)
        )
    if family:
        query = query.filter(Product.fragrance_family.ilike(family.strip()))
    ordering = {
        "newest": Product.created_at.desc(),
        "price_asc": Product.price_ngn.asc(),
        "price_desc": Product.price_ngn.desc(),
        "name": Product.name.asc(),
    }[sort]
    return query.order_by(ordering).all()

@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id, Product.is_active.is_(True)).first()
    if not product:
        raise HTTPException(status_code=404, detail="Fragrance not found")
    return product
