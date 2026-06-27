from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])


@router.get("", summary="Module status")
def module_status() -> dict:
    return {"module": "order", "status": "ok"}
