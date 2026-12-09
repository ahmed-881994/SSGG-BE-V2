"""Unit tests for ProgressionService — repository mocked."""

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
import importlib
import sys
import types

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Register lightweight app.services package so progression_service loads without __init__ side effects
_services_pkg = types.ModuleType("app.services")
_services_pkg.__path__ = [str(ROOT / "app" / "services")]
sys.modules["app.services"] = _services_pkg

from app.core.exceptions import InvalidOperationError
from app.models.progression_model import (
    CARD_STATUS_ACTIVE,
    CARD_STATUS_LOCKED,
    LOCKED_REASON_TRANSFER,
    STAGE_ENTITY_TYPE_ID,
)
from app.repositories.progression_repository import ProgressionRepository
from app.schemas.progression_schema import ProgressionTemplatePut

progression_service_mod = importlib.import_module("app.services.progression_service")
ProgressionService = progression_service_mod.ProgressionService


def _make_entity(entity_id, entity_type_id, parent_id=None, name_en="E"):
    return SimpleNamespace(
        entity_id=entity_id,
        entity_type_id=entity_type_id,
        entity_parent_id=parent_id,
        entity_name_en=name_en,
        entity_name_ar=None,
    )


def _make_req(req_id, level_id, name="Knots", sort_order=1, is_active=True):
    return SimpleNamespace(
        id=req_id,
        level_id=level_id,
        name_en=name,
        name_ar=None,
        sort_order=sort_order,
        is_active=is_active,
    )


def _make_level(level_id, stage_id, name="Beginner", sort_order=1, requirements=None):
    return SimpleNamespace(
        id=level_id,
        stage_entity_id=stage_id,
        name_en=name,
        name_ar=None,
        sort_order=sort_order,
        requirements=requirements or [],
    )


def _make_snapshot(snap_id, card_id, source_id, name="Knots", completion=None):
    return SimpleNamespace(
        id=snap_id,
        card_id=card_id,
        source_requirement_id=source_id,
        level_name_en="Beginner",
        level_name_ar=None,
        level_sort_order=1,
        name_en=name,
        name_ar=None,
        sort_order=1,
        completion=completion,
    )


def _make_card(
    card_id,
    member_id="m1",
    team_id=20,
    stage_id=10,
    status=CARD_STATUS_ACTIVE,
    snapshots=None,
    completions=None,
):
    return SimpleNamespace(
        id=card_id,
        member_id=member_id,
        team_entity_id=team_id,
        stage_entity_id=stage_id,
        status=status,
        started_at=datetime.utcnow(),
        locked_at=None,
        locked_reason=None,
        snapshot_requirements=snapshots or [],
        completions=completions or [],
    )


@pytest.fixture
def svc():
    session = MagicMock()
    service = ProgressionService(session)
    service.repo = MagicMock()
    service.db = session
    return service


def test_resolve_stage_walks_parents():
    team = _make_entity(20, 1, parent_id=10)
    stage = _make_entity(10, STAGE_ENTITY_TYPE_ID)

    def get_entity(eid):
        return {20: team, 10: stage}.get(eid)

    repo = ProgressionRepository.__new__(ProgressionRepository)
    repo.db = MagicMock()
    repo.get_entity = get_entity
    assert repo.resolve_stage_entity_id(20) == 10
    assert repo.resolve_stage_entity_id(10) == 10


def test_open_card_creates_snapshots(svc):
    svc.resolve_stage_entity_id = MagicMock(return_value=10)
    svc.repo.get_active_card.return_value = None
    final = _make_card(1, snapshots=[_make_snapshot(1, 1, 101), _make_snapshot(2, 1, 102)])
    svc._create_card_from_template = MagicMock(return_value=final)

    result = svc.open_card_for_assignment("m1", 20)
    assert result is final
    svc._create_card_from_template.assert_called_once_with("m1", 20, 10)


def test_same_stage_transfer_carries_completions(svc):
    old_completion = SimpleNamespace(
        snapshot_requirement_id=501,
        marked_by_member_id="leader1",
        marked_at=datetime.utcnow(),
        leader_name_en="Leader",
        leader_name_ar=None,
    )
    old_snap = _make_snapshot(501, 1, 101, completion=old_completion)
    old_card = _make_card(1, team_id=20, snapshots=[old_snap], completions=[old_completion])

    new_snap_match = _make_snapshot(601, 2, 101)
    new_snap_other = _make_snapshot(602, 2, 102, name="Promise")
    new_card = _make_card(2, team_id=21, snapshots=[new_snap_match, new_snap_other])

    svc.repo.get_active_card.return_value = old_card
    svc.repo.lock_card.return_value = old_card
    svc.resolve_stage_entity_id = MagicMock(side_effect=lambda tid: 10)
    svc._create_card_from_template = MagicMock(return_value=new_card)

    carried = []
    svc.repo.add_completion.side_effect = lambda c: carried.append(c) or c
    progression_service_mod.MemberProgressionCompletion = lambda **kwargs: SimpleNamespace(**kwargs)

    result = svc.handle_transfer("m1", 20, 21)
    assert result is new_card
    svc.repo.lock_card.assert_called_with(old_card, LOCKED_REASON_TRANSFER)
    assert len(carried) == 1
    assert carried[0].snapshot_requirement_id == 601
    assert carried[0].marked_by_member_id == "leader1"


def test_cross_stage_transfer_does_not_carry(svc):
    old_completion = SimpleNamespace(
        snapshot_requirement_id=501,
        marked_by_member_id="leader1",
        marked_at=datetime.utcnow(),
        leader_name_en="Leader",
        leader_name_ar=None,
    )
    old_snap = _make_snapshot(501, 1, 101, completion=old_completion)
    old_card = _make_card(
        1, team_id=20, stage_id=10, snapshots=[old_snap], completions=[old_completion]
    )
    new_card = _make_card(2, team_id=31, stage_id=30, snapshots=[_make_snapshot(701, 2, 201)])

    svc.repo.get_active_card.return_value = old_card
    svc.repo.lock_card.return_value = old_card
    svc.resolve_stage_entity_id = MagicMock(side_effect=lambda tid: 10 if tid == 20 else 30)
    svc._create_card_from_template = MagicMock(return_value=new_card)

    svc.handle_transfer("m1", 20, 31)
    svc.repo.add_completion.assert_not_called()


def test_template_put_does_not_touch_cards(svc):
    svc._ensure_stage_entity = MagicMock()
    svc.repo.delete_levels_for_stage = MagicMock()
    level_obj = SimpleNamespace(id=5)
    svc.repo.add_level.side_effect = lambda level: level_obj
    svc.repo.add_requirement = MagicMock()
    svc.get_template = MagicMock(return_value=MagicMock())

    # Avoid SQLAlchemy model construction under mocked engine
    progression_service_mod.ProgressionLevel = lambda **kwargs: SimpleNamespace(id=5, **kwargs)
    progression_service_mod.ProgressionRequirement = lambda **kwargs: SimpleNamespace(**kwargs)

    body = ProgressionTemplatePut.model_validate(
        {
            "Levels": [
                {
                    "Name": {"EN": "Pro"},
                    "SortOrder": 1,
                    "Requirements": [{"Name": {"EN": "Skill"}, "SortOrder": 1}],
                }
            ]
        }
    )
    svc.put_template(10, body)
    svc.repo.delete_levels_for_stage.assert_called_once_with(10)
    assert svc.repo.create_card.call_count == 0
    assert svc.repo.lock_card.call_count == 0


def test_complete_forbidden_on_locked_card(svc):
    locked = _make_card(1, status=CARD_STATUS_LOCKED, snapshots=[_make_snapshot(501, 1, 101)])
    svc.repo.get_card.return_value = locked
    with pytest.raises(InvalidOperationError) as exc:
        svc.complete_requirement(1, 501, "leader1")
    assert exc.value.name == "CardLocked"
