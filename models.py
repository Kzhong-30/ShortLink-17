from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base


class Link(Base):
    __tablename__ = "links"

    id = Column(Integer, primary_key=True, index=True)
    original_url = Column(String, index=True)
    short_code = Column(String, unique=True, index=True)
    manage_token = Column(String)
    user_identifier = Column(String, index=True)
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    clicks = relationship("ClickLog", back_populates="link", cascade="all, delete-orphan")


class ClickLog(Base):
    __tablename__ = "click_logs"

    id = Column(Integer, primary_key=True, index=True)
    link_id = Column(Integer, ForeignKey("links.id"))
    ip_address = Column(String)
    user_agent = Column(String)
    device_type = Column(String)
    clicked_at = Column(DateTime(timezone=True), server_default=func.now())

    link = relationship("Link", back_populates="clicks")
