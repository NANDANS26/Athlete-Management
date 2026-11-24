"""
Athlete Management Platform - Notifications & Community API
Endpoints for user alerts, messaging preferences, and community discussion feed.
"""

from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
import uuid
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, desc, func

from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.database.models.notification import (
    Notification,
    NotificationPreference,
    CommunityPost,
    CommunityComment,
)
from backend.app.core.dependencies import get_current_user
from backend.app.core.exceptions import NotFoundException

router = APIRouter(tags=["Notifications & Community"])


# --- Schemas ---

class NotificationPreferenceUpdate(BaseModel):
    recruitment_alerts: Optional[bool] = None
    training_reminders: Optional[bool] = None
    health_warnings: Optional[bool] = None
    community_updates: Optional[bool] = None


class CommunityPostCreate(BaseModel):
    content: str
    title: Optional[str] = None  # Frontend alias
    sport: Optional[str] = "General"
    media_url: Optional[str] = None


class CommunityCommentCreate(BaseModel):
    content: str


# --- Endpoints ---

@router.get("/notifications")
def list_notifications(
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notifs = db.scalars(
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(desc(Notification.created_at))
        .limit(limit)
    ).all()

    return [
        {
            "id": str(n.id),
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "isRead": n.is_read,
            "actionUrl": n.action_url,
            "createdAt": n.created_at.isoformat(),
        }
        for n in notifs
    ]


@router.patch("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != current_user.id:
        raise NotFoundException("Notification not found")

    n.is_read = True
    db.commit()
    return {"message": "Notification marked as read"}


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(Notification.user_id == current_user.id, Notification.is_read == False).update(
        {"is_read": True}
    )
    db.commit()
    return {"message": "All notifications marked as read"}


@router.get("/notifications/preferences")
def get_notification_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.scalars(select(NotificationPreference).where(NotificationPreference.user_id == current_user.id)).first()
    if not pref:
        pref = NotificationPreference(user_id=current_user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)

    return {
        "recruitmentAlerts": pref.recruitment_alerts,
        "trainingReminders": pref.training_reminders,
        "healthWarnings": pref.health_warnings,
        "communityUpdates": pref.community_updates,
    }


@router.patch("/notifications/preferences")
def update_notification_preferences(
    payload: NotificationPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = db.scalars(select(NotificationPreference).where(NotificationPreference.user_id == current_user.id)).first()
    if not pref:
        pref = NotificationPreference(user_id=current_user.id)
        db.add(pref)

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(pref, k, v)

    db.commit()
    return {"message": "Preferences updated successfully"}


# --- Community Endpoints ---

@router.get("/community/posts")
def list_community_posts(
    sport: Optional[str] = None,
    limit: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
):
    query = (
        select(CommunityPost, User.full_name)
        .join(User, CommunityPost.author_id == User.id)
    )
    if sport and sport.lower() != "all":
        query = query.where(CommunityPost.sport == sport)

    query = query.order_by(desc(CommunityPost.created_at)).limit(limit)
    posts = db.execute(query).all()

    return [
        {
            "id": str(p.id),
            "authorName": author_name,
            "content": p.content,
            "title": p.content[:40],
            "sport": p.sport,
            "mediaUrl": p.media_url,
            "likesCount": p.likes_count,
            "upvotes": p.likes_count,
            "commentsCount": p.comments_count,
            "createdAt": p.created_at.isoformat(),
        }
        for p, author_name in posts
    ]


@router.post("/community/posts", status_code=status.HTTP_201_CREATED)
def create_community_post(
    payload: CommunityPostCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content_text = payload.content
    if payload.title and payload.title not in payload.content:
        content_text = f"{payload.title}\n{payload.content}"

    post = CommunityPost(
        author_id=current_user.id,
        content=content_text,
        sport=payload.sport or "General",
        media_url=payload.media_url,
        likes_count=0,
        comments_count=0,
    )
    db.add(post)
    db.commit()
    db.refresh(post)

    return {
        "id": str(post.id),
        "content": post.content,
        "authorName": current_user.full_name,
        "createdAt": post.created_at.isoformat(),
    }


@router.post("/community/posts/{post_id}/vote")
def vote_community_post(
    post_id: uuid.UUID,
    direction: str = Query("up", pattern="^(up|down)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = db.get(CommunityPost, post_id)
    if not post:
        raise NotFoundException("Post not found")

    if direction == "up":
        post.likes_count += 1
    elif post.likes_count > 0:
        post.likes_count -= 1

    db.commit()
    return {"likesCount": post.likes_count, "upvotes": post.likes_count}
