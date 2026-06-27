from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/assignment", tags=["assignment"])


@router.get("", summary="Module status")
def module_status() -> dict:
    return {"module": "assignment", "status": "ok"}
