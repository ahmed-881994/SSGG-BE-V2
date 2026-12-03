from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.config.logging_config import logger
from app.core.exceptions import (
    EntityDoesNotExistError,
    InvalidOperationError,
    ServiceError,
)
from app.models.progression_model import (
    CARD_STATUS_ACTIVE,
    CARD_STATUS_LOCKED,
    LOCKED_REASON_REMOVED,
    LOCKED_REASON_TRANSFER,
    MemberProgressionCompletion,
    MemberProgressionRequirement,
    ProgressionLevel,
    ProgressionRequirement,
    STAGE_ENTITY_TYPE_ID,
)
from app.repositories.progression_repository import ProgressionRepository
from app.schemas.progression_schema import (
    ProgressionCardDetailResponse,
    ProgressionCardSummaryResponse,
    ProgressionCompletionResponse,
    ProgressionLeaderResponse,
    ProgressionLevelProgressResponse,
    ProgressionLevelResponse,
    ProgressionRequirementCreate,
    ProgressionRequirementPatch,
    ProgressionRequirementResponse,
    ProgressionTemplatePut,
    ProgressionTemplateResponse,
    MemberProgressionHistoryResponse,
    SnapshotRequirementResponse,
    TeamProgressionResponse,
)


class ProgressionService:
    def __init__(self, db_session: Session):
        self.db = db_session
        self.repo = ProgressionRepository(db_session)

    # ------------------------------------------------------------------
    # Stage helpers
    # ------------------------------------------------------------------

    def resolve_stage_entity_id(self, team_entity_id: int) -> Optional[int]:
        return self.repo.resolve_stage_entity_id(team_entity_id)

    def _ensure_stage_entity(self, stage_entity_id: int) -> None:
        entity = self.repo.get_entity(stage_entity_id)
        if not entity:
            raise EntityDoesNotExistError(
                message=f"Stage entity {stage_entity_id} not found",
                name="StageEntityID",
            )
        if entity.entity_type_id != STAGE_ENTITY_TYPE_ID:
            raise InvalidOperationError(
                message=f"Entity {stage_entity_id} is not a Stage (EntityTypeID={STAGE_ENTITY_TYPE_ID})",
                name="StageEntityID",
            )

    def _entity_name(self, entity_id: int) -> Optional[Dict[str, Optional[str]]]:
        entity = self.repo.get_entity(entity_id)
        if not entity:
            return None
        return {"en": entity.entity_name_en, "ar": entity.entity_name_ar}

    def _member_name(self, member_id: str) -> Optional[Dict[str, Optional[str]]]:
        member = self.repo.get_member(member_id)
        if not member:
            return None
        return {"en": member.name_en, "ar": member.name_ar}

    # ------------------------------------------------------------------
    # Template CRUD
    # ------------------------------------------------------------------

    def get_template(self, stage_entity_id: int) -> ProgressionTemplateResponse:
        self._ensure_stage_entity(stage_entity_id)
        levels = self.repo.get_levels_for_stage(stage_entity_id)
        return ProgressionTemplateResponse(
            stage_entity_id=stage_entity_id,
            levels=[
                ProgressionLevelResponse(
                    level_id=level.id,
                    name={"en": level.name_en, "ar": level.name_ar},
                    sort_order=level.sort_order,
                    requirements=[
                        ProgressionRequirementResponse(
                            requirement_id=req.id,
                            name={"en": req.name_en, "ar": req.name_ar},
                            sort_order=req.sort_order,
                            is_active=req.is_active,
                        )
                        for req in sorted(level.requirements, key=lambda r: (r.sort_order, r.id))
                    ],
                )
                for level in levels
            ],
        )

    def put_template(self, stage_entity_id: int, body: ProgressionTemplatePut) -> ProgressionTemplateResponse:
        """Replace live template for a stage. Does not mutate existing member card snapshots."""
        try:
            self._ensure_stage_entity(stage_entity_id)
            self.repo.delete_levels_for_stage(stage_entity_id)

            for level_in in body.levels:
                level = ProgressionLevel(
                    stage_entity_id=stage_entity_id,
                    name_en=level_in.name.en or "",
                    name_ar=level_in.name.ar,
                    sort_order=level_in.sort_order,
                )
                self.repo.add_level(level)
                for req_in in level_in.requirements:
                    self.repo.add_requirement(
                        ProgressionRequirement(
                            level_id=level.id,
                            name_en=req_in.name.en or "",
                            name_ar=req_in.name.ar,
                            sort_order=req_in.sort_order,
                            is_active=req_in.is_active,
                        )
                    )

            self.repo.commit()
            return self.get_template(stage_entity_id)
        except (EntityDoesNotExistError, InvalidOperationError):
            raise
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to put progression template: {e}", exc_info=True)
            raise ServiceError(message=str(e), name="ProgressionTemplatePut")

    def create_requirement(
        self, stage_entity_id: int, body: ProgressionRequirementCreate
    ) -> ProgressionRequirementResponse:
        try:
            self._ensure_stage_entity(stage_entity_id)
            level = self.repo.get_level(body.level_id)
            if not level or level.stage_entity_id != stage_entity_id:
                raise EntityDoesNotExistError(
                    message=f"Level {body.level_id} not found for stage {stage_entity_id}",
                    name="LevelID",
                )
            req = self.repo.add_requirement(
                ProgressionRequirement(
                    level_id=body.level_id,
                    name_en=body.name.en or "",
                    name_ar=body.name.ar,
                    sort_order=body.sort_order,
                    is_active=True,
                )
            )
            self.repo.commit()
            return ProgressionRequirementResponse(
                requirement_id=req.id,
                name={"en": req.name_en, "ar": req.name_ar},
                sort_order=req.sort_order,
                is_active=req.is_active,
            )
        except (EntityDoesNotExistError, InvalidOperationError):
            raise
        except Exception as e:
            self.db.rollback()
            raise ServiceError(message=str(e), name="ProgressionRequirementCreate")

    def patch_requirement(
        self, requirement_id: int, body: ProgressionRequirementPatch
    ) -> ProgressionRequirementResponse:
        try:
            req = self.repo.get_requirement(requirement_id)
            if not req:
                raise EntityDoesNotExistError(
                    message=f"Requirement {requirement_id} not found",
                    name="RequirementID",
                )
            if body.name is not None:
                if body.name.en is not None:
                    req.name_en = body.name.en
                if body.name.ar is not None:
                    req.name_ar = body.name.ar
            if body.sort_order is not None:
                req.sort_order = body.sort_order
            if body.level_id is not None:
                level = self.repo.get_level(body.level_id)
                if not level:
                    raise EntityDoesNotExistError(
                        message=f"Level {body.level_id} not found",
                        name="LevelID",
                    )
                req.level_id = body.level_id
            if body.is_active is not None:
                req.is_active = body.is_active
            self.repo.commit()
            return ProgressionRequirementResponse(
                requirement_id=req.id,
                name={"en": req.name_en, "ar": req.name_ar},
                sort_order=req.sort_order,
                is_active=req.is_active,
            )
        except (EntityDoesNotExistError, InvalidOperationError):
            raise
        except Exception as e:
            self.db.rollback()
            raise ServiceError(message=str(e), name="ProgressionRequirementPatch")

    def soft_delete_requirement(self, requirement_id: int) -> None:
        try:
            req = self.repo.get_requirement(requirement_id)
            if not req:
                raise EntityDoesNotExistError(
                    message=f"Requirement {requirement_id} not found",
                    name="RequirementID",
                )
            req.is_active = False
            self.repo.commit()
        except EntityDoesNotExistError:
            raise
        except Exception as e:
            self.db.rollback()
            raise ServiceError(message=str(e), name="ProgressionRequirementDelete")

    # ------------------------------------------------------------------
    # Card lifecycle (assign / transfer / remove)
    # ------------------------------------------------------------------

    def open_card_for_assignment(self, member_id: str, team_entity_id: int) -> Optional[Any]:
        """Open Active card for a member assigned to a team. Empty template still creates a card."""
        try:
            stage_id = self.resolve_stage_entity_id(team_entity_id)
            if stage_id is None:
                logger.warning(
                    f"No Stage ancestor for team {team_entity_id}; skipping progression card for {member_id}"
                )
                return None

            existing = self.repo.get_active_card(member_id)
            if existing:
                if existing.team_entity_id == team_entity_id:
                    return existing
                self.repo.lock_card(existing, LOCKED_REASON_TRANSFER)

            return self._create_card_from_template(member_id, team_entity_id, stage_id)
        except Exception as e:
            logger.error(
                f"Failed to open progression card for member {member_id} on team {team_entity_id}: {e}",
                exc_info=True,
            )
            # Do not fail membership assignment
            self.db.rollback()
            return None

    def handle_transfer(
        self, member_id: str, from_entity_id: int, to_entity_id: int
    ) -> Optional[Any]:
        try:
            from_stage = self.resolve_stage_entity_id(from_entity_id)
            to_stage = self.resolve_stage_entity_id(to_entity_id)

            old_card = self.repo.get_active_card(member_id)
            old_completions: List[MemberProgressionCompletion] = []
            if old_card:
                old_completions = list(old_card.completions or [])
                # Map source_requirement_id -> completion for carry
                old_snap_by_id = {s.id: s for s in (old_card.snapshot_requirements or [])}
                self.repo.lock_card(old_card, LOCKED_REASON_TRANSFER)
            else:
                old_snap_by_id = {}

            if to_stage is None:
                logger.warning(
                    f"No Stage ancestor for destination team {to_entity_id}; "
                    f"locked old card only for {member_id}"
                )
                self.repo.commit()
                return None

            new_card = self._create_card_from_template(member_id, to_entity_id, to_stage, commit=False)

            if from_stage is not None and from_stage == to_stage and old_completions:
                self._carry_completions(old_completions, old_snap_by_id, new_card)

            self.repo.commit()
            return new_card
        except Exception as e:
            logger.error(
                f"Failed progression handle_transfer for {member_id}: {e}",
                exc_info=True,
            )
            self.db.rollback()
            return None

    def lock_card_on_remove(self, member_id: str, team_entity_id: int) -> None:
        try:
            card = self.repo.get_active_card(member_id)
            if card and card.team_entity_id == team_entity_id:
                self.repo.lock_card(card, LOCKED_REASON_REMOVED)
                self.repo.commit()
        except Exception as e:
            logger.error(f"Failed to lock progression card on remove: {e}", exc_info=True)
            self.db.rollback()

    def _create_card_from_template(
        self,
        member_id: str,
        team_entity_id: int,
        stage_entity_id: int,
        commit: bool = True,
    ):
        card = self.repo.create_card(member_id, team_entity_id, stage_entity_id)
        levels = self.repo.get_levels_for_stage(stage_entity_id)
        for level in levels:
            for req in sorted(level.requirements, key=lambda r: (r.sort_order, r.id)):
                if not req.is_active:
                    continue
                self.repo.add_snapshot_requirement(
                    MemberProgressionRequirement(
                        card_id=card.id,
                        source_requirement_id=req.id,
                        level_name_en=level.name_en,
                        level_name_ar=level.name_ar,
                        level_sort_order=level.sort_order,
                        name_en=req.name_en,
                        name_ar=req.name_ar,
                        sort_order=req.sort_order,
                    )
                )
        if commit:
            self.repo.commit()
        else:
            self.repo.flush()
        return self.repo.get_card(card.id)

    def _carry_completions(
        self,
        old_completions: List[MemberProgressionCompletion],
        old_snap_by_id: Dict[int, MemberProgressionRequirement],
        new_card,
    ) -> None:
        new_by_source = {
            s.source_requirement_id: s
            for s in (new_card.snapshot_requirements or [])
            if s.source_requirement_id is not None
        }
        for completion in old_completions:
            old_snap = old_snap_by_id.get(completion.snapshot_requirement_id)
            if not old_snap or old_snap.source_requirement_id is None:
                continue
            new_snap = new_by_source.get(old_snap.source_requirement_id)
            if not new_snap:
                continue
            self.repo.add_completion(
                MemberProgressionCompletion(
                    card_id=new_card.id,
                    snapshot_requirement_id=new_snap.id,
                    marked_by_member_id=completion.marked_by_member_id,
                    marked_at=completion.marked_at,
                    leader_name_en=completion.leader_name_en,
                    leader_name_ar=completion.leader_name_ar,
                )
            )

    # ------------------------------------------------------------------
    # Mark Done
    # ------------------------------------------------------------------

    def complete_requirement(
        self, card_id: int, snapshot_requirement_id: int, leader_member_id: str
    ) -> ProgressionCompletionResponse:
        try:
            card = self.repo.get_card(card_id)
            if not card:
                raise EntityDoesNotExistError(
                    message=f"Card {card_id} not found",
                    name="CardID",
                )
            if card.status != CARD_STATUS_ACTIVE:
                raise InvalidOperationError(
                    message="Cannot mark Done on a locked progression card",
                    name="CardLocked",
                )

            snapshot = self.repo.get_snapshot_requirement(snapshot_requirement_id)
            if not snapshot or snapshot.card_id != card_id:
                raise EntityDoesNotExistError(
                    message=f"Snapshot requirement {snapshot_requirement_id} not found on card {card_id}",
                    name="SnapshotRequirementID",
                )
            if snapshot.completion is not None:
                raise InvalidOperationError(
                    message="Requirement already completed",
                    name="AlreadyCompleted",
                )

            leader = self.repo.get_member(leader_member_id)
            leader_en = leader.name_en if leader else None
            leader_ar = leader.name_ar if leader else None

            completion = self.repo.add_completion(
                MemberProgressionCompletion(
                    card_id=card_id,
                    snapshot_requirement_id=snapshot_requirement_id,
                    marked_by_member_id=leader_member_id,
                    marked_at=datetime.utcnow(),
                    leader_name_en=leader_en,
                    leader_name_ar=leader_ar,
                )
            )
            self.repo.commit()
            return ProgressionCompletionResponse(
                completion_id=completion.id,
                snapshot_requirement_id=snapshot_requirement_id,
                card_id=card_id,
                marked_at=completion.marked_at,
                leader=ProgressionLeaderResponse(
                    member_id=leader_member_id,
                    name={"en": leader_en, "ar": leader_ar},
                ),
            )
        except (EntityDoesNotExistError, InvalidOperationError):
            raise
        except Exception as e:
            self.db.rollback()
            raise ServiceError(message=str(e), name="CompleteRequirement")

    # ------------------------------------------------------------------
    # Reads + progress calculation
    # ------------------------------------------------------------------

    def _calc_progress(self, card) -> Tuple[float, str, int, int, List[ProgressionLevelProgressResponse]]:
        snaps = list(card.snapshot_requirements or [])
        by_level: Dict[Tuple[int, str, Optional[str]], List] = defaultdict(list)
        for snap in snaps:
            key = (snap.level_sort_order, snap.level_name_en, snap.level_name_ar)
            by_level[key].append(snap)

        levels_out: List[ProgressionLevelProgressResponse] = []
        total = 0
        completed = 0
        ordered_keys = sorted(by_level.keys(), key=lambda k: k[0])

        for level_sort, name_en, name_ar in ordered_keys:
            reqs = sorted(by_level[(level_sort, name_en, name_ar)], key=lambda s: (s.sort_order, s.id))
            level_total = len(reqs)
            level_done = sum(1 for r in reqs if r.completion is not None)
            total += level_total
            completed += level_done
            pct = (level_done / level_total * 100.0) if level_total else 0.0
            levels_out.append(
                ProgressionLevelProgressResponse(
                    name={"en": name_en, "ar": name_ar},
                    sort_order=level_sort,
                    total=level_total,
                    completed=level_done,
                    progress_percent=pct,
                    requirements=[self._snapshot_to_response(r) for r in reqs],
                )
            )

        overall = (completed / total * 100.0) if total else 0.0
        current_level = "Not Started"
        if total == 0:
            current_level = "Not Started"
        elif completed == 0:
            current_level = "Not Started"
        elif completed == total:
            current_level = levels_out[-1].name.en if levels_out else "Complete"
        else:
            for lvl in levels_out:
                if lvl.completed < lvl.total:
                    if lvl.completed > 0 or (levels_out and levels_out[0] == lvl):
                        current_level = lvl.name.en or "In Progress"
                    break
            else:
                current_level = "In Progress"
            # If first incomplete has 0 and previous complete, use that level name
            for i, lvl in enumerate(levels_out):
                if lvl.completed < lvl.total:
                    if i > 0 and levels_out[i - 1].completed == levels_out[i - 1].total:
                        current_level = lvl.name.en or "In Progress"
                    elif lvl.completed > 0:
                        current_level = "In Progress"
                    else:
                        current_level = lvl.name.en or "In Progress"
                    break

        return overall, current_level or "Not Started", total, completed, levels_out

    def _snapshot_to_response(self, snap: MemberProgressionRequirement) -> SnapshotRequirementResponse:
        completion = None
        if snap.completion is not None:
            c = snap.completion
            completion = ProgressionCompletionResponse(
                completion_id=c.id,
                snapshot_requirement_id=c.snapshot_requirement_id,
                card_id=c.card_id,
                marked_at=c.marked_at,
                leader=ProgressionLeaderResponse(
                    member_id=c.marked_by_member_id,
                    name={"en": c.leader_name_en, "ar": c.leader_name_ar},
                ),
            )
        return SnapshotRequirementResponse(
            snapshot_requirement_id=snap.id,
            source_requirement_id=snap.source_requirement_id,
            name={"en": snap.name_en, "ar": snap.name_ar},
            sort_order=snap.sort_order,
            level_name={"en": snap.level_name_en, "ar": snap.level_name_ar},
            level_sort_order=snap.level_sort_order,
            completion=completion,
        )

    def _card_summary(self, card) -> ProgressionCardSummaryResponse:
        overall, current_level, total, completed, _ = self._calc_progress(card)
        return ProgressionCardSummaryResponse(
            card_id=card.id,
            status=card.status,
            member_id=card.member_id,
            member_name=self._member_name(card.member_id),
            team_entity_id=card.team_entity_id,
            team_name=self._entity_name(card.team_entity_id),
            stage_entity_id=card.stage_entity_id,
            stage_name=self._entity_name(card.stage_entity_id),
            started_at=card.started_at,
            locked_at=card.locked_at,
            locked_reason=card.locked_reason,
            overall_progress=overall,
            current_level=current_level,
            total_requirements=total,
            total_completed=completed,
        )

    def get_card_detail(self, card_id: int) -> ProgressionCardDetailResponse:
        card = self.repo.get_card(card_id)
        if not card:
            raise EntityDoesNotExistError(
                message=f"Card {card_id} not found",
                name="CardID",
            )
        overall, current_level, total, completed, levels = self._calc_progress(card)
        return ProgressionCardDetailResponse(
            card_id=card.id,
            status=card.status,
            member_id=card.member_id,
            member_name=self._member_name(card.member_id),
            team_entity_id=card.team_entity_id,
            team_name=self._entity_name(card.team_entity_id),
            stage_entity_id=card.stage_entity_id,
            stage_name=self._entity_name(card.stage_entity_id),
            started_at=card.started_at,
            locked_at=card.locked_at,
            locked_reason=card.locked_reason,
            overall_progress=overall,
            current_level=current_level,
            total_requirements=total,
            total_completed=completed,
            levels=levels,
        )

    def get_member_progression(self, member_id: str) -> MemberProgressionHistoryResponse:
        if not self.repo.get_member(member_id):
            raise EntityDoesNotExistError(
                message=f"Member {member_id} not found",
                name="MemberID",
            )
        cards = self.repo.get_cards_for_member(member_id)
        return MemberProgressionHistoryResponse(
            member_id=member_id,
            cards=[self._card_summary(c) for c in cards],
        )

    def get_team_progression(self, team_entity_id: int) -> TeamProgressionResponse:
        if not self.repo.get_entity(team_entity_id):
            raise EntityDoesNotExistError(
                message=f"Entity {team_entity_id} not found",
                name="TeamEntityID",
            )
        stage_id = self.resolve_stage_entity_id(team_entity_id)
        cards = self.repo.get_active_cards_for_team(team_entity_id)
        return TeamProgressionResponse(
            team_entity_id=team_entity_id,
            stage_entity_id=stage_id,
            cards=[self._card_summary(c) for c in cards],
        )
