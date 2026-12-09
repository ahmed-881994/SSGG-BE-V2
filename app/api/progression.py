from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config.logging_config import logger
from app.core.database import get_db_session
from app.core.dependencies import get_user_in_token
from app.core.exceptions import (
    EntityDoesNotExistError,
    InvalidOperationError,
    ServiceError,
)
from app.models.user_model import User
from app.schemas.common_schema import SuccessResponse
from app.schemas.progression_schema import (
    ProgressionCardDetailResponse,
    ProgressionCompletionResponse,
    ProgressionRequirementCreate,
    ProgressionRequirementPatch,
    ProgressionRequirementResponse,
    ProgressionTemplatePut,
    ProgressionTemplateResponse,
)
from app.services.progression_service import ProgressionService

router = APIRouter(
    prefix="/progression",
    tags=["Progression"],
    dependencies=[Depends(get_user_in_token)],
)


@router.get(
    "/stages/{stage_entity_id}/template",
    response_model=ProgressionTemplateResponse,
)
def get_stage_template(stage_entity_id: int, db: Session = Depends(get_db_session)):
    try:
        return ProgressionService(db).get_template(stage_entity_id)
    except EntityDoesNotExistError as e:
        raise HTTPException(status_code=404, detail=e.message)
    except InvalidOperationError as e:
        raise HTTPException(status_code=400, detail=e.message)
    except ServiceError as e:
        raise HTTPException(status_code=500, detail=e.message)
    except Exception as e:
        logger.error(f"Unexpected error getting progression template: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Unexpected error")


@router.put(
    "/stages/{stage_entity_id}/template",
    response_model=ProgressionTemplateResponse,
)
def put_stage_template(
    stage_entity_id: int,
    body: ProgressionTemplatePut,
    db: Session = Depends(get_db_session),
):
    try:
        return ProgressionService(db).put_template(stage_entity_id, body)
    except EntityDoesNotExistError as e:
        raise HTTPException(status_code=404, detail=e.message)
    except InvalidOperationError as e:
        raise HTTPException(status_code=400, detail=e.message)
    except ServiceError as e:
        raise HTTPException(status_code=500, detail=e.message)
    except Exception as e:
        logger.error(f"Unexpected error putting progression template: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Unexpected error")


@router.post(
    "/stages/{stage_entity_id}/requirements",
    response_model=ProgressionRequirementResponse,
    status_code=201,
)
def create_requirement(
    stage_entity_id: int,
    body: ProgressionRequirementCreate,
    db: Session = Depends(get_db_session),
):
    try:
        return ProgressionService(db).create_requirement(stage_entity_id, body)
    except EntityDoesNotExistError as e:
        raise HTTPException(status_code=404, detail=e.message)
    except InvalidOperationError as e:
        raise HTTPException(status_code=400, detail=e.message)
    except ServiceError as e:
        raise HTTPException(status_code=500, detail=e.message)
    except Exception as e:
        logger.error(f"Unexpected error creating requirement: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Unexpected error")


@router.patch(
    "/requirements/{requirement_id}",
    response_model=ProgressionRequirementResponse,
)
def patch_requirement(
    requirement_id: int,
    body: ProgressionRequirementPatch,
    db: Session = Depends(get_db_session),
):
    try:
        return ProgressionService(db).patch_requirement(requirement_id, body)
    except EntityDoesNotExistError as e:
        raise HTTPException(status_code=404, detail=e.message)
    except InvalidOperationError as e:
        raise HTTPException(status_code=400, detail=e.message)
    except ServiceError as e:
        raise HTTPException(status_code=500, detail=e.message)
    except Exception as e:
        logger.error(f"Unexpected error patching requirement: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Unexpected error")


@router.delete(
    "/requirements/{requirement_id}",
    response_model=SuccessResponse,
)
def delete_requirement(requirement_id: int, db: Session = Depends(get_db_session)):
    try:
        ProgressionService(db).soft_delete_requirement(requirement_id)
        return SuccessResponse(message="Requirement deactivated successfully.")
    except EntityDoesNotExistError as e:
        raise HTTPException(status_code=404, detail=e.message)
    except ServiceError as e:
        raise HTTPException(status_code=500, detail=e.message)
    except Exception as e:
        logger.error(f"Unexpected error deleting requirement: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Unexpected error")


@router.get("/cards/{card_id}", response_model=ProgressionCardDetailResponse)
def get_card(card_id: int, db: Session = Depends(get_db_session)):
    try:
        return ProgressionService(db).get_card_detail(card_id)
    except EntityDoesNotExistError as e:
        raise HTTPException(status_code=404, detail=e.message)
    except ServiceError as e:
        raise HTTPException(status_code=500, detail=e.message)
    except Exception as e:
        logger.error(f"Unexpected error getting card: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Unexpected error")


@router.post(
    "/cards/{card_id}/requirements/{snapshot_requirement_id}/complete",
    response_model=ProgressionCompletionResponse,
)
def complete_requirement(
    card_id: int,
    snapshot_requirement_id: int,
    db: Session = Depends(get_db_session),
    user: User = Depends(get_user_in_token),
):
    try:
        leader_member_id = user.user_id
        return ProgressionService(db).complete_requirement(
            card_id, snapshot_requirement_id, leader_member_id
        )
    except EntityDoesNotExistError as e:
        raise HTTPException(status_code=404, detail=e.message)
    except InvalidOperationError as e:
        status = 409 if e.name in ("AlreadyCompleted", "CardLocked") else 400
        raise HTTPException(status_code=status, detail=e.message)
    except ServiceError as e:
        raise HTTPException(status_code=500, detail=e.message)
    except Exception as e:
        logger.error(f"Unexpected error completing requirement: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Unexpected error")
