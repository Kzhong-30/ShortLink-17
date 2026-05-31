from fastapi import FastAPI, Depends, HTTPException, Header, Request, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc, func
from datetime import datetime, timedelta, timezone
from typing import Optional

from database import engine, get_db
import models
import schemas
from utils import base62_encode, generate_manage_token, detect_device_type, generate_user_identifier

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Short Link Service", description="Internal short link service")


def get_user_identifier(request: Request) -> str:
    client_ip = request.client.host if request.client else "unknown"
    user_agent = request.headers.get("user-agent", "")
    return generate_user_identifier(client_ip, user_agent)


def verify_manage_token(
    short_code: str,
    x_manage_token: Optional[str] = Header(None),
    db: Session = Depends(get_db)
) -> models.Link:
    link = db.query(models.Link).filter(models.Link.short_code == short_code).first()
    if not link:
        raise HTTPException(status_code=404, detail="Short link not found")
    
    if not x_manage_token or x_manage_token != link.manage_token:
        raise HTTPException(status_code=401, detail="Invalid or missing manage token")
    
    return link


@app.post("/links", response_model=schemas.LinkResponse, status_code=201)
def create_link(
    link_data: schemas.LinkCreate,
    request: Request,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_user_identifier)
):
    if link_data.custom_code:
        existing = db.query(models.Link).filter(
            models.Link.short_code == link_data.custom_code
        ).first()
        if existing:
            raise HTTPException(status_code=409, detail="Custom code already exists")
        short_code = link_data.custom_code
    else:
        temp_link = models.Link(
            original_url=str(link_data.original_url),
            short_code="",
            manage_token=generate_manage_token(),
            user_identifier=user_id,
            expires_at=link_data.expires_at
        )
        db.add(temp_link)
        db.commit()
        db.refresh(temp_link)
        
        short_code = base62_encode(temp_link.id)
        temp_link.short_code = short_code
        db.commit()
        db.refresh(temp_link)
        
        return temp_link
    
    link = models.Link(
        original_url=str(link_data.original_url),
        short_code=short_code,
        manage_token=generate_manage_token(),
        user_identifier=user_id,
        expires_at=link_data.expires_at
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    
    return link


@app.get("/{short_code}")
def redirect_to_original(
    short_code: str,
    request: Request,
    db: Session = Depends(get_db)
):
    link = db.query(models.Link).filter(models.Link.short_code == short_code).first()
    
    if not link:
        raise HTTPException(status_code=404, detail="Short link not found")
    
    if link.expires_at and datetime.now(timezone.utc) > link.expires_at:
        raise HTTPException(status_code=410, detail="Short link has expired")
    
    client_ip = request.client.host if request.client else "unknown"
    user_agent = request.headers.get("user-agent", "")
    device_type = detect_device_type(user_agent)
    
    click_log = models.ClickLog(
        link_id=link.id,
        ip_address=client_ip,
        user_agent=user_agent,
        device_type=device_type
    )
    db.add(click_log)
    db.commit()
    
    return RedirectResponse(url=link.original_url, status_code=302)


@app.get("/links/{short_code}/stats", response_model=schemas.LinkStatsResponse)
def get_link_stats(
    link: models.Link = Depends(verify_manage_token),
    db: Session = Depends(get_db)
):
    total_clicks = db.query(models.ClickLog).filter(models.ClickLog.link_id == link.id).count()
    
    seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
    daily_stats_raw = db.query(
        func.date(models.ClickLog.clicked_at).label("date"),
        func.count(models.ClickLog.id).label("clicks")
    ).filter(
        models.ClickLog.link_id == link.id,
        models.ClickLog.clicked_at >= seven_days_ago
    ).group_by(
        func.date(models.ClickLog.clicked_at)
    ).all()
    
    daily_stats_dict = {row.date: row.clicks for row in daily_stats_raw}
    daily_stats = []
    for i in range(7):
        day = (datetime.now(timezone.utc) - timedelta(days=6-i)).strftime("%Y-%m-%d")
        daily_stats.append(schemas.DailyStats(
            date=day,
            clicks=daily_stats_dict.get(day, 0)
        ))
    
    device_stats_raw = db.query(
        models.ClickLog.device_type,
        func.count(models.ClickLog.id).label("count")
    ).filter(
        models.ClickLog.link_id == link.id
    ).group_by(
        models.ClickLog.device_type
    ).all()
    
    device_distribution = [
        schemas.DeviceStats(device=row.device_type, count=row.count)
        for row in device_stats_raw
    ]
    
    recent_clicks = db.query(models.ClickLog).filter(
        models.ClickLog.link_id == link.id
    ).order_by(
        desc(models.ClickLog.clicked_at)
    ).limit(50).all()
    
    return schemas.LinkStatsResponse(
        total_clicks=total_clicks,
        daily_stats=daily_stats,
        device_distribution=device_distribution,
        recent_clicks=recent_clicks
    )


@app.delete("/links/{short_code}", status_code=204)
def delete_link(
    link: models.Link = Depends(verify_manage_token),
    db: Session = Depends(get_db)
):
    db.delete(link)
    db.commit()
    return None


@app.get("/links", response_model=schemas.PaginatedLinksResponse)
def get_user_links(
    user_id: str = Depends(get_user_identifier),
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc"),
    search: Optional[str] = Query(None)
):
    query = db.query(models.Link).filter(models.Link.user_identifier == user_id)
    
    if search:
        query = query.filter(
            models.Link.original_url.contains(search) | 
            models.Link.short_code.contains(search)
        )
    
    sort_column = getattr(models.Link, sort_by, models.Link.created_at)
    if sort_order == "desc":
        query = query.order_by(desc(sort_column))
    else:
        query = query.order_by(asc(sort_column))
    
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    
    items_with_clicks = []
    for item in items:
        click_count = db.query(models.ClickLog).filter(
            models.ClickLog.link_id == item.id
        ).count()
        items_with_clicks.append(schemas.LinkListResponse(
            short_code=item.short_code,
            original_url=item.original_url,
            expires_at=item.expires_at,
            created_at=item.created_at,
            total_clicks=click_count
        ))
    
    return schemas.PaginatedLinksResponse(
        items=items_with_clicks,
        total=total,
        page=page,
        page_size=page_size
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
