from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base_model import Base

STAGE_ENTITY_TYPE_ID = 2
CARD_STATUS_ACTIVE = "Active"
CARD_STATUS_LOCKED = "Locked"
LOCKED_REASON_TRANSFER = "Transfer"
LOCKED_REASON_REMOVED = "Removed"


class ProgressionLevel(Base):
    __tablename__ = "progression_levels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    stage_entity_id: Mapped[int] = mapped_column(Integer, ForeignKey("entities.entity_id"), nullable=False, index=True)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    name_ar: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    requirements: Mapped[list["ProgressionRequirement"]] = relationship(
        "ProgressionRequirement",
        back_populates="level",
        cascade="all, delete-orphan",
        order_by="ProgressionRequirement.sort_order",
    )


class ProgressionRequirement(Base):
    __tablename__ = "progression_requirements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    level_id: Mapped[int] = mapped_column(Integer, ForeignKey("progression_levels.id"), nullable=False, index=True)
    name_en: Mapped[str] = mapped_column(String(255), nullable=False)
    name_ar: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    level: Mapped["ProgressionLevel"] = relationship("ProgressionLevel", back_populates="requirements")


class MemberProgressionCard(Base):
    __tablename__ = "member_progression_cards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(String(255), ForeignKey("members.member_id"), nullable=False, index=True)
    team_entity_id: Mapped[int] = mapped_column(Integer, ForeignKey("entities.entity_id"), nullable=False, index=True)
    stage_entity_id: Mapped[int] = mapped_column(Integer, ForeignKey("entities.entity_id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=CARD_STATUS_ACTIVE)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    locked_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    locked_reason: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    snapshot_requirements: Mapped[list["MemberProgressionRequirement"]] = relationship(
        "MemberProgressionRequirement",
        back_populates="card",
        cascade="all, delete-orphan",
        order_by="MemberProgressionRequirement.level_sort_order, MemberProgressionRequirement.sort_order",
    )
    completions: Mapped[list["MemberProgressionCompletion"]] = relationship(
        "MemberProgressionCompletion",
        back_populates="card",
        cascade="all, delete-orphan",
    )


class MemberProgressionRequirement(Base):
    __tablename__ = "member_progression_requirements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_id: Mapped[int] = mapped_column(Integer, ForeignKey("member_progression_cards.id"), nullable=False, index=True)
    source_requirement_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    level_name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    level_name_ar: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    level_sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    name_en: Mapped[str] = mapped_column(String(255), nullable=False)
    name_ar: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    card: Mapped["MemberProgressionCard"] = relationship("MemberProgressionCard", back_populates="snapshot_requirements")
    completion: Mapped[Optional["MemberProgressionCompletion"]] = relationship(
        "MemberProgressionCompletion",
        back_populates="snapshot_requirement",
        uselist=False,
    )


class MemberProgressionCompletion(Base):
    __tablename__ = "member_progression_completions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_id: Mapped[int] = mapped_column(Integer, ForeignKey("member_progression_cards.id"), nullable=False, index=True)
    snapshot_requirement_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("member_progression_requirements.id"), nullable=False, unique=True
    )
    marked_by_member_id: Mapped[str] = mapped_column(String(100), nullable=False)
    marked_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    leader_name_en: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    leader_name_ar: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    card: Mapped["MemberProgressionCard"] = relationship("MemberProgressionCard", back_populates="completions")
    snapshot_requirement: Mapped["MemberProgressionRequirement"] = relationship(
        "MemberProgressionRequirement", back_populates="completion"
    )
