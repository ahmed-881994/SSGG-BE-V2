from datetime import datetime
from typing import List, Optional

from pydantic import Field

from app.schemas.base_schema import BaseSchema
from app.schemas.common_schema import NameObject


# --- Template requests ---

class ProgressionRequirementInput(BaseSchema):
    name: NameObject = Field(alias="Name")
    sort_order: int = Field(alias="SortOrder", default=0)
    requirement_id: Optional[int] = Field(alias="RequirementID", default=None)
    is_active: bool = Field(alias="IsActive", default=True)


class ProgressionLevelInput(BaseSchema):
    name: NameObject = Field(alias="Name")
    sort_order: int = Field(alias="SortOrder", default=0)
    level_id: Optional[int] = Field(alias="LevelID", default=None)
    requirements: List[ProgressionRequirementInput] = Field(alias="Requirements", default_factory=list)


class ProgressionTemplatePut(BaseSchema):
    levels: List[ProgressionLevelInput] = Field(alias="Levels")


class ProgressionRequirementCreate(BaseSchema):
    level_id: int = Field(alias="LevelID")
    name: NameObject = Field(alias="Name")
    sort_order: int = Field(alias="SortOrder", default=0)


class ProgressionRequirementPatch(BaseSchema):
    name: Optional[NameObject] = Field(alias="Name", default=None)
    sort_order: Optional[int] = Field(alias="SortOrder", default=None)
    level_id: Optional[int] = Field(alias="LevelID", default=None)
    is_active: Optional[bool] = Field(alias="IsActive", default=None)


# --- Template responses ---

class ProgressionRequirementResponse(BaseSchema):
    requirement_id: int = Field(alias="RequirementID")
    name: NameObject = Field(alias="Name")
    sort_order: int = Field(alias="SortOrder")
    is_active: bool = Field(alias="IsActive")


class ProgressionLevelResponse(BaseSchema):
    level_id: int = Field(alias="LevelID")
    name: NameObject = Field(alias="Name")
    sort_order: int = Field(alias="SortOrder")
    requirements: List[ProgressionRequirementResponse] = Field(alias="Requirements")


class ProgressionTemplateResponse(BaseSchema):
    stage_entity_id: int = Field(alias="StageEntityID")
    levels: List[ProgressionLevelResponse] = Field(alias="Levels")


# --- Card / completion responses ---

class ProgressionLeaderResponse(BaseSchema):
    member_id: str = Field(alias="MemberID")
    name: NameObject = Field(alias="Name")


class ProgressionCompletionResponse(BaseSchema):
    completion_id: int = Field(alias="CompletionID")
    snapshot_requirement_id: int = Field(alias="SnapshotRequirementID")
    card_id: int = Field(alias="CardID")
    marked_at: datetime = Field(alias="MarkedAt")
    leader: ProgressionLeaderResponse = Field(alias="Leader")


class SnapshotRequirementResponse(BaseSchema):
    snapshot_requirement_id: int = Field(alias="SnapshotRequirementID")
    source_requirement_id: Optional[int] = Field(alias="SourceRequirementID", default=None)
    name: NameObject = Field(alias="Name")
    sort_order: int = Field(alias="SortOrder")
    level_name: NameObject = Field(alias="LevelName")
    level_sort_order: int = Field(alias="LevelSortOrder")
    completion: Optional[ProgressionCompletionResponse] = Field(alias="Completion", default=None)


class ProgressionLevelProgressResponse(BaseSchema):
    name: NameObject = Field(alias="Name")
    sort_order: int = Field(alias="SortOrder")
    total: int = Field(alias="Total")
    completed: int = Field(alias="Completed")
    progress_percent: float = Field(alias="ProgressPercent")
    requirements: List[SnapshotRequirementResponse] = Field(alias="Requirements")


class ProgressionCardSummaryResponse(BaseSchema):
    card_id: int = Field(alias="CardID")
    status: str = Field(alias="Status")
    member_id: str = Field(alias="MemberID")
    member_name: Optional[NameObject] = Field(alias="MemberName", default=None)
    team_entity_id: int = Field(alias="TeamEntityID")
    team_name: Optional[NameObject] = Field(alias="TeamName", default=None)
    stage_entity_id: int = Field(alias="StageEntityID")
    stage_name: Optional[NameObject] = Field(alias="StageName", default=None)
    started_at: datetime = Field(alias="StartedAt")
    locked_at: Optional[datetime] = Field(alias="LockedAt", default=None)
    locked_reason: Optional[str] = Field(alias="LockedReason", default=None)
    overall_progress: float = Field(alias="OverallProgress")
    current_level: str = Field(alias="CurrentLevel")
    total_requirements: int = Field(alias="TotalRequirements")
    total_completed: int = Field(alias="TotalCompleted")


class ProgressionCardDetailResponse(ProgressionCardSummaryResponse):
    levels: List[ProgressionLevelProgressResponse] = Field(alias="Levels")


class MemberProgressionHistoryResponse(BaseSchema):
    member_id: str = Field(alias="MemberID")
    cards: List[ProgressionCardSummaryResponse] = Field(alias="Cards")


class TeamProgressionResponse(BaseSchema):
    team_entity_id: int = Field(alias="TeamEntityID")
    stage_entity_id: Optional[int] = Field(alias="StageEntityID", default=None)
    cards: List[ProgressionCardSummaryResponse] = Field(alias="Cards")
