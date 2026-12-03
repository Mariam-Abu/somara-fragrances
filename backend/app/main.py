from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from app.config import settings
from app.database import Base, engine, SessionLocal
from app.models import User
from app.security import hash_password
from app.routers import auth, products, admin, orders, newsletter, uploads
from app.rate_limit import limiter

@asynccontextmanager
async def lifespan(_app: FastAPI):
    _ = _app
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == settings.admin_email).first()
        if not existing:
            db.add(User(
                email=settings.admin_email,
                hashed_password=hash_password(settings.admin_password),
                role="admin",
                is_active=True,
            ))
            db.commit()
    finally:
        db.close()
    yield

app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health", tags=["Health"])
def health():
    return {"status": "ok", "service": "Somara Fragrances API"}

app.include_router(auth.router, prefix="/api")
app.include_router(products.router, prefix="/api")
app.include_router(admin.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
app.include_router(orders.paystack_router, prefix="/api")
app.include_router(newsletter.router, prefix="/api")
app.include_router(uploads.router, prefix="/api")

Path(settings.upload_directory).mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.upload_directory), name="uploads")
