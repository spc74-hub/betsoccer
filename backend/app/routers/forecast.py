"""Pronosticador. Solo para el usuario administrador.

Las sugerencias son una ayuda personal: el resto de jugadores ni ve el panel ni
puede llamar a estos endpoints (`require_admin`). No escribe pronosticos; solo
propone marcadores que el usuario guarda, o no, desde la pantalla de siempre.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_admin
from app.database import get_db
from app.models.models import User
from app.services import forecast

router = APIRouter(prefix="/api/forecast", tags=["forecast"])


@router.get("")
async def forecasts(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Marcador sugerido (final y descanso) para los proximos partidos."""
    return await forecast.get_forecasts(db)


@router.post("/refresh")
async def refresh(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Vuelve a bajar cuotas y resultados saltandose la cache."""
    return await forecast.get_forecasts(db, force=True)
