from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import NewsletterSubscriber
from app.schemas import NewsletterSignup, NewsletterSignupOut, NewsletterUnsubscribe
from app.rate_limit import limiter

router = APIRouter(prefix="/newsletter", tags=["Newsletter"])


@router.post("/subscribe", response_model=NewsletterSignupOut)
@limiter.limit("5/minute")
def subscribe(data: NewsletterSignup, request: Request, db: Session = Depends(get_db)):
    _ = request
    if data.website:
        raise HTTPException(status_code=400, detail="Unable to process this subscription")
    email = str(data.email).strip().lower()
    subscriber = db.query(NewsletterSubscriber).filter(
        NewsletterSubscriber.email == email
    ).first()
    if subscriber:
        if not subscriber.is_active:
            subscriber.is_active = True
            db.commit()
            return {"message": "Your subscription has been restored. Thank you."}
        return {"message": "This email address is already subscribed."}

    db.add(NewsletterSubscriber(email=email))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if not db.query(NewsletterSubscriber).filter(
            NewsletterSubscriber.email == email
        ).first():
            raise HTTPException(status_code=409, detail="Could not save this subscription") from exc
    return {"message": "Thank you for subscribing"}


@router.post("/unsubscribe", response_model=NewsletterSignupOut)
@limiter.limit("5/minute")
def unsubscribe(data: NewsletterUnsubscribe, request: Request, db: Session = Depends(get_db)):
    _ = request
    subscriber = db.query(NewsletterSubscriber).filter(
        NewsletterSubscriber.email == str(data.email).strip().lower()
    ).first()
    if subscriber and subscriber.is_active:
        subscriber.is_active = False
        db.commit()
    return {"message": "If subscribed, this address has been unsubscribed"}
