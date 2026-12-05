from datetime import datetime
from typing import List, Optional

from sqlalchemy.orm import Session, joinedload

from app.models.entity_model import Entity
from app.models.member_model import Member
from app.models.progression_model import (
    CARD_STATUS_ACTIVE,
    CARD_STATUS_LOCKED,
    MemberProgressionCard,
    MemberProgressionCompletion,
    MemberProgressionRequirement,
    ProgressionLevel,
    ProgressionRequirement,
    STAGE_ENTITY_TYPE_ID,
)
from app.repositories.base_repository import BaseRepository


class ProgressionRepository(BaseRepository[MemberProgressionCard]):
    def __init__(self, db: Session):
        super().__init__(db, MemberProgressionCard)

    def get_entity(self, entity_id: int) -> Optional[Entity]:
        return self.db.query(Entity).filter(Entity.entity_id == entity_id).first()

    def get_member(self, member_id: str) -> Optional[Member]:
        return self.db.query(Member).filter(Member.member_id == member_id).first()

    def resolve_stage_entity_id(self, team_entity_id: int) -> Optional[int]:
        """Walk parents until EntityTypeID == 2 (Stage)."""
        current = self.get_entity(team_entity_id)
        seen = set()
        while current is not None and current.entity_id not in seen:
            seen.add(current.entity_id)
            if current.entity_type_id == STAGE_ENTITY_TYPE_ID:
                return current.entity_id
            if current.entity_parent_id is None:
                return None
            current = self.get_entity(current.entity_parent_id)
        return None

    def get_levels_for_stage(self, stage_entity_id: int) -> List[ProgressionLevel]:
        return (
            self.db.query(ProgressionLevel)
            .options(joinedload(ProgressionLevel.requirements))
            .filter(ProgressionLevel.stage_entity_id == stage_entity_id)
            .order_by(ProgressionLevel.sort_order.asc(), ProgressionLevel.id.asc())
            .all()
        )

    def get_level(self, level_id: int) -> Optional[ProgressionLevel]:
        return self.db.query(ProgressionLevel).filter(ProgressionLevel.id == level_id).first()

    def get_requirement(self, requirement_id: int) -> Optional[ProgressionRequirement]:
        return (
            self.db.query(ProgressionRequirement)
            .filter(ProgressionRequirement.id == requirement_id)
            .first()
        )

    def delete_levels_for_stage(self, stage_entity_id: int) -> None:
        levels = self.get_levels_for_stage(stage_entity_id)
        for level in levels:
            self.db.delete(level)
        self.db.flush()

    def add_level(self, level: ProgressionLevel) -> ProgressionLevel:
        self.db.add(level)
        self.db.flush()
        return level

    def add_requirement(self, requirement: ProgressionRequirement) -> ProgressionRequirement:
        self.db.add(requirement)
        self.db.flush()
        return requirement

    def get_active_card(self, member_id: str) -> Optional[MemberProgressionCard]:
        return (
            self.db.query(MemberProgressionCard)
            .options(
                joinedload(MemberProgressionCard.snapshot_requirements).joinedload(
                    MemberProgressionRequirement.completion
                ),
                joinedload(MemberProgressionCard.completions),
            )
            .filter(
                MemberProgressionCard.member_id == member_id,
                MemberProgressionCard.status == CARD_STATUS_ACTIVE,
            )
            .first()
        )

    def get_card(self, card_id: int) -> Optional[MemberProgressionCard]:
        return (
            self.db.query(MemberProgressionCard)
            .options(
                joinedload(MemberProgressionCard.snapshot_requirements).joinedload(
                    MemberProgressionRequirement.completion
                ),
                joinedload(MemberProgressionCard.completions),
            )
            .filter(MemberProgressionCard.id == card_id)
            .first()
        )

    def get_cards_for_member(self, member_id: str) -> List[MemberProgressionCard]:
        return (
            self.db.query(MemberProgressionCard)
            .options(
                joinedload(MemberProgressionCard.snapshot_requirements).joinedload(
                    MemberProgressionRequirement.completion
                ),
                joinedload(MemberProgressionCard.completions),
            )
            .filter(MemberProgressionCard.member_id == member_id)
            .order_by(MemberProgressionCard.started_at.desc())
            .all()
        )

    def get_active_cards_for_team(self, team_entity_id: int) -> List[MemberProgressionCard]:
        return (
            self.db.query(MemberProgressionCard)
            .options(
                joinedload(MemberProgressionCard.snapshot_requirements).joinedload(
                    MemberProgressionRequirement.completion
                ),
                joinedload(MemberProgressionCard.completions),
            )
            .filter(
                MemberProgressionCard.team_entity_id == team_entity_id,
                MemberProgressionCard.status == CARD_STATUS_ACTIVE,
            )
            .all()
        )

    def lock_card(self, card: MemberProgressionCard, reason: str) -> MemberProgressionCard:
        card.status = CARD_STATUS_LOCKED
        card.locked_at = datetime.utcnow()
        card.locked_reason = reason
        self.db.flush()
        return card

    def create_card(
        self,
        member_id: str,
        team_entity_id: int,
        stage_entity_id: int,
    ) -> MemberProgressionCard:
        card = MemberProgressionCard()
        card.member_id = member_id
        card.team_entity_id = team_entity_id
        card.stage_entity_id = stage_entity_id
        card.status = CARD_STATUS_ACTIVE
        card.started_at = datetime.utcnow()
        self.db.add(card)
        self.db.flush()
        return card

    def add_snapshot_requirement(
        self, snapshot: MemberProgressionRequirement
    ) -> MemberProgressionRequirement:
        self.db.add(snapshot)
        self.db.flush()
        return snapshot

    def add_completion(
        self, completion: MemberProgressionCompletion
    ) -> MemberProgressionCompletion:
        self.db.add(completion)
        self.db.flush()
        return completion

    def get_snapshot_requirement(
        self, snapshot_id: int
    ) -> Optional[MemberProgressionRequirement]:
        return (
            self.db.query(MemberProgressionRequirement)
            .options(joinedload(MemberProgressionRequirement.completion))
            .filter(MemberProgressionRequirement.id == snapshot_id)
            .first()
        )

    def commit(self) -> None:
        self.db.commit()

    def flush(self) -> None:
        self.db.flush()
