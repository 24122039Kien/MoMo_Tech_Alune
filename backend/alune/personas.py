"""The demo personas: the same seeded histories the ML toolbox scores (alune/ml/datagen)."""

from functools import lru_cache

from alune.ml.datagen.personas import PersonaData, build_all
from alune.schemas import Persona


@lru_cache
def _by_user() -> dict[str, PersonaData]:
    return build_all()


def list_personas() -> list[Persona]:
    return [data.persona for data in _by_user().values()]


def by_persona_id(persona_id: str) -> PersonaData | None:
    return next((d for d in _by_user().values() if d.persona.persona_id == persona_id), None)


def by_user_id(user_id: str) -> PersonaData:
    return _by_user()[user_id]
