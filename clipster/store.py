"""
Clipboard history persistence using SQLite + SQLAlchemy.
"""

import os
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from sqlalchemy import create_engine, Column, Integer, String, DateTime, LargeBinary, text
from sqlalchemy.orm import DeclarativeBase, Session

from clipster import config


class Base(DeclarativeBase):
    pass


class ClipEntry(Base):
    __tablename__ = "clip_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    entry_type = Column(String, nullable=False, default="text")
    content = Column(String, nullable=True, unique=True)
    image_data = Column(LargeBinary, nullable=True)
    copied_at = Column(DateTime, default=datetime.utcnow, nullable=False)


@dataclass
class ClipItem:
    id: int
    entry_type: str
    content: Optional[str]
    image_data: Optional[bytes]
    copied_at: datetime


class Store:
    def __init__(self):
        os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
        self.engine = create_engine(f"sqlite:///{config.DB_PATH}")
        Base.metadata.create_all(self.engine)
        self._migrate()

    def _migrate(self):
        """Add new columns to existing DB without losing history."""
        with self.engine.connect() as conn:
            result = conn.execute(text("PRAGMA table_info(clip_history)"))
            cols = {row[1] for row in result}
            if "entry_type" not in cols:
                conn.execute(text("ALTER TABLE clip_history ADD COLUMN entry_type VARCHAR NOT NULL DEFAULT 'text'"))
                conn.commit()
            if "image_data" not in cols:
                conn.execute(text("ALTER TABLE clip_history ADD COLUMN image_data BLOB"))
                conn.commit()

    def add(self, content: str) -> None:
        """Add text entry, or bump timestamp if already exists."""
        if not content or not content.strip():
            return
        with Session(self.engine) as session:
            existing = session.query(ClipEntry).filter_by(content=content).first()
            if existing:
                existing.copied_at = datetime.utcnow()
                existing.entry_type = "text"
            else:
                session.add(ClipEntry(entry_type="text", content=content, copied_at=datetime.utcnow()))
            session.commit()
            self._enforce_limit(session)

    def add_image(self, image_data: bytes, image_hash: str) -> None:
        """Add image entry using its SHA-256 hash as dedup key."""
        with Session(self.engine) as session:
            existing = session.query(ClipEntry).filter_by(content=image_hash).first()
            if existing:
                existing.copied_at = datetime.utcnow()
                existing.image_data = image_data
            else:
                session.add(ClipEntry(
                    entry_type="image",
                    content=image_hash,
                    image_data=image_data,
                    copied_at=datetime.utcnow(),
                ))
            session.commit()
            self._enforce_limit(session)

    def get_all(self) -> list[ClipItem]:
        """Return all entries ordered by most recent first."""
        with Session(self.engine) as session:
            entries = (
                session.query(ClipEntry)
                .order_by(ClipEntry.copied_at.desc())
                .all()
            )
            return [
                ClipItem(
                    id=e.id,
                    entry_type=e.entry_type or "text",
                    content=e.content,
                    image_data=e.image_data,
                    copied_at=e.copied_at,
                )
                for e in entries
            ]

    def delete(self, content: str) -> None:
        with Session(self.engine) as session:
            session.query(ClipEntry).filter_by(content=content).delete()
            session.commit()

    def clear(self) -> None:
        with Session(self.engine) as session:
            session.execute(text("DELETE FROM clip_history"))
            session.commit()

    def _enforce_limit(self, session: Session) -> None:
        count = session.query(ClipEntry).count()
        if count > config.MAX_HISTORY:
            oldest = (
                session.query(ClipEntry)
                .order_by(ClipEntry.copied_at.asc())
                .limit(count - config.MAX_HISTORY)
                .all()
            )
            for entry in oldest:
                session.delete(entry)
            session.commit()