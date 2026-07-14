"""Mock webhook endpoint."""

import structlog
from fastapi import APIRouter, Request

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.post("/mock")
async def mock_webhook(request: Request) -> dict[str, str]:
    """Receive simulated alert webhook payloads."""
    payload = await request.json()
    logger.info("mock_webhook_received", payload=payload)
    return {"status": "received"}
