from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/catalog", tags=["catalog"])


@router.get("", summary="Module status")
def module_status() -> dict:
    return {"module": "catalog", "status": "ok"}
