from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from typing import Literal, Optional

class ProductBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str = Field(min_length=1, max_length=140)
    category: Optional[str] = Field(default=None, max_length=80)
    description: Optional[str] = None
    top_notes: Optional[str] = None
    heart_notes: Optional[str] = None
    base_notes: Optional[str] = None
    size_ml: int = Field(default=50, ge=1, le=500)
    price_ngn: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    price_10ml_ngn: Optional[Decimal] = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    stock_quantity: int = Field(default=0, ge=0)
    stock_10ml_quantity: int = Field(default=0, ge=0)
    image_url: Optional[str] = Field(default=None, max_length=1000)
    fragrance_family: Optional[str] = Field(default=None, max_length=80)
    intensity: Optional[str] = Field(default=None, max_length=40)
    occasions: Optional[str] = Field(default=None, max_length=255)
    is_active: bool = True

class ProductCreate(ProductBase):
    pass

class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    slug: Optional[str] = Field(default=None, min_length=1, max_length=140)
    category: Optional[str] = Field(default=None, max_length=80)
    description: Optional[str] = None
    top_notes: Optional[str] = None
    heart_notes: Optional[str] = None
    base_notes: Optional[str] = None
    size_ml: Optional[int] = Field(default=None, ge=1, le=500)
    price_ngn: Optional[Decimal] = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    price_10ml_ngn: Optional[Decimal] = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    stock_quantity: Optional[int] = Field(default=None, ge=0)
    stock_10ml_quantity: Optional[int] = Field(default=None, ge=0)
    image_url: Optional[str] = Field(default=None, max_length=1000)
    fragrance_family: Optional[str] = Field(default=None, max_length=80)
    intensity: Optional[str] = Field(default=None, max_length=40)
    occasions: Optional[str] = Field(default=None, max_length=255)
    is_active: Optional[bool] = None
    stock_change_reason: Optional[str] = Field(default=None, max_length=255)

class ProductOut(ProductBase):
    id: int
    reserved_quantity: int
    available_quantity: int
    reserved_10ml_quantity: int
    available_10ml_quantity: int
    model_config = ConfigDict(from_attributes=True)

class OrderItemIn(BaseModel):
    product_id: int = Field(gt=0)
    size_ml: Optional[int] = Field(default=None, ge=1, le=500)
    quantity: int = Field(ge=1, le=30)

class OrderCreate(BaseModel):
    customer_name: str = Field(min_length=2, max_length=160)
    customer_email: EmailStr
    customer_phone: str = Field(min_length=7, max_length=40)
    delivery_state: str = Field(min_length=2, max_length=100)
    delivery_city: Optional[str] = Field(default=None, min_length=2, max_length=100)
    delivery_address: str = Field(min_length=5, max_length=1000)
    items: list[OrderItemIn] = Field(min_length=1)


class OrderQuoteRequest(BaseModel):
    delivery_state: str = Field(min_length=2, max_length=100)
    delivery_city: Optional[str] = Field(default=None, min_length=2, max_length=100)
    items: list[OrderItemIn] = Field(min_length=1)


class OrderStatusUpdate(BaseModel):
    order_status: str = Field(pattern="^(pending|confirmed|processing|dispatched|delivered|cancelled)$")
    note: Optional[str] = Field(default=None, max_length=2000)


class OrderItemOut(BaseModel):
    product_id: int
    product_name: str
    size_ml: Optional[int]
    quantity: int
    unit_price_ngn: Decimal
    line_total_ngn: Decimal
    model_config = ConfigDict(from_attributes=True)


class OrderOut(BaseModel):
    reference: str
    subtotal_ngn: Decimal
    delivery_fee_ngn: Decimal
    total_ngn: Decimal
    payment_status: str
    order_status: str
    created_at: datetime
    items: list[OrderItemOut]
    reservation_expires_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class TrackingRequest(BaseModel):
    reference: str = Field(pattern=r"^SOM-[A-F0-9]{24}$")
    email: EmailStr


class TrackingItemOut(BaseModel):
    product_name: str
    size_ml: Optional[int]
    quantity: int
    unit_price_ngn: Decimal
    line_total_ngn: Decimal


class TrackingTimelineStep(BaseModel):
    key: str
    label: str
    completed: bool
    occurred_at: Optional[datetime] = None


class TrackingOut(BaseModel):
    reference: str
    order_status: str
    payment_status: str
    created_at: datetime
    subtotal_ngn: Decimal
    delivery_fee_ngn: Decimal
    total_ngn: Decimal
    delivery_state: str
    delivery_city: Optional[str]
    delivery_address: str
    items: list[TrackingItemOut]
    timeline: list[TrackingTimelineStep]
    exception_status: Optional[str] = None

class PaymentInitOut(BaseModel):
    authorization_url: str
    access_code: str
    reference: str


class DeliveryZoneCreate(BaseModel):
    state: str = Field(min_length=2, max_length=100)
    city: Optional[str] = Field(default=None, max_length=100)
    fee_ngn: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    is_active: bool = True


class DeliveryZoneOut(DeliveryZoneCreate):
    id: int
    model_config = ConfigDict(from_attributes=True)


class DeliveryZoneUpdate(BaseModel):
    state: Optional[str] = Field(default=None, min_length=2, max_length=100)
    city: Optional[str] = Field(default=None, max_length=100)
    fee_ngn: Optional[Decimal] = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    is_active: Optional[bool] = None


class NewsletterSignup(BaseModel):
    email: EmailStr
    consent: Literal[True]
    website: str = Field(default="", max_length=200)


class NewsletterSignupOut(BaseModel):
    message: str


class NewsletterUnsubscribe(BaseModel):
    email: EmailStr


class QuizAnswers(BaseModel):
    family: Optional[str] = Field(default=None, max_length=80)
    notes: list[str] = Field(default_factory=list, max_length=10)
    intensity: Optional[str] = Field(default=None, max_length=40)
    occasion: Optional[str] = Field(default=None, max_length=80)


class OrderQuoteLineOut(BaseModel):
    product_id: int
    product_name: str
    size_ml: int
    quantity: int
    unit_price_ngn: Decimal
    line_total_ngn: Decimal


class OrderQuoteOut(BaseModel):
    subtotal_ngn: Decimal
    delivery_fee_ngn: Decimal
    total_ngn: Decimal
    items: list[OrderQuoteLineOut]


class OrderHistoryOut(BaseModel):
    from_status: Optional[str]
    to_status: str
    note: Optional[str]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class OrderAdminOut(BaseModel):
    id: int
    reference: str
    customer_name: str
    customer_email: str
    customer_phone: str
    delivery_state: str
    delivery_city: Optional[str]
    delivery_address: str
    subtotal_ngn: Decimal
    delivery_fee_ngn: Decimal
    total_ngn: Decimal
    payment_status: str
    payment_environment: Optional[str]
    payment_reference: Optional[str]
    payment_transaction_id: Optional[str]
    payment_method: Optional[str]
    paid_at: Optional[datetime]
    order_status: str
    created_at: datetime
    items: list[OrderItemOut]
    history: list[OrderHistoryOut]
    model_config = ConfigDict(from_attributes=True)
