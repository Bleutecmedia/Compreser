"""Modelos compartidos del motor: perfiles de calidad y resultado por imagen."""
from collections import namedtuple
from dataclasses import dataclass
from pathlib import Path

# Perfil de calidad: rango [min_quality, max_quality] que los optimizadores
# lossy usan como objetivo. None/None = solo optimización sin pérdida.
Profile = namedtuple("Profile", "name min_quality max_quality")

PROFILES: dict[str, Profile] = {
    "agresivo": Profile("agresivo", 40, 70),
    "balanceado": Profile("balanceado", 65, 85),
    "lossless": Profile("lossless", None, None),
}

DEFAULT_PROFILE = "balanceado"


@dataclass
class ImageResult:
    """Resultado de optimizar un archivo. `note` explica casos especiales
    (sin mejora, animado, error...)."""
    src: Path
    dst: Path
    orig_size: int
    final_size: int
    note: str

    @property
    def saved(self) -> int:
        return self.orig_size - self.final_size

    @property
    def pct(self) -> float:
        if self.orig_size == 0:
            return 0.0
        return self.saved / self.orig_size * 100

    @property
    def improved(self) -> bool:
        return self.final_size < self.orig_size
