"""Constantes hidráulicas, de simulación y visualización para Ciudad Bicentenario SWMM."""

from __future__ import annotations

RATIONAL_COEFFICIENT: float = 0.00278
SINK_NODE_ID: str = "31"
DEFAULT_DURATION_MINUTES: int = 60
DEFAULT_TIME_STEP_MINUTES: int = 1
DEFAULT_DRY_WEATHER_FLOW_M3S: float = 0.0

COLOR_SCALE: tuple[dict, ...] = (
    {
        "min_pct": 0.0,
        "max_pct": 25.0,
        "name": "Verde",
        "hex": "#2ECC71",
        "label": "Baja utilización",
    },
    {
        "min_pct": 25.0,
        "max_pct": 50.0,
        "name": "Amarillo",
        "hex": "#F1C40F",
        "label": "Utilización moderada",
    },
    {
        "min_pct": 50.0,
        "max_pct": 75.0,
        "name": "Naranja",
        "hex": "#E67E22",
        "label": "Utilización alta",
    },
    {
        "min_pct": 75.0,
        "max_pct": 100.0,
        "name": "Rojo",
        "hex": "#E74C3C",
        "label": "Cercana a la capacidad máxima",
    },
    {
        "min_pct": 100.0,
        "max_pct": None,
        "name": "Rojo oscuro",
        "hex": "#8B0000",
        "label": "Capacidad excedida",
    },
)

# Coordenadas normalizadas (x, y) en [0.0, 1.0] siguiendo la topología visual del Anexo 2.
NODE_COORDS: dict[str, tuple[float, float]] = {
    # Sumidero principal (izquierda-centro)
    "31": (0.06, 0.55),
    # Fuentes superiores
    "6": (0.45, 0.94),
    "9": (0.88, 0.92),
    # Fuentes inferiores
    "1": (0.10, 0.14),
    "27": (0.22, 0.12),
    "19": (0.42, 0.10),
    "20": (0.55, 0.10),
    "18": (0.68, 0.10),
    "17": (0.82, 0.10),
    # Nodos de cámara / unión (numéricos)
    "3": (0.22, 0.34),
    "5": (0.36, 0.78),
    "7": (0.54, 0.82),
    "8": (0.72, 0.84),
    "10": (0.84, 0.76),
    "11": (0.76, 0.68),
    "12": (0.68, 0.60),
    "13": (0.62, 0.52),
    "14": (0.56, 0.44),
    "15": (0.66, 0.36),
    "16": (0.76, 0.28),
    "21": (0.52, 0.24),
    "22": (0.44, 0.26),
    "23": (0.38, 0.36),
    "24": (0.34, 0.48),
    "25": (0.28, 0.58),
    "26": (0.22, 0.66),
    "29": (0.18, 0.48),
    "30": (0.12, 0.54),
    # Nodos de cámara / unión (alfabéticos)
    "A": (0.30, 0.70),
    "B": (0.38, 0.66),
    "C": (0.46, 0.64),
    "D": (0.54, 0.66),
    "E": (0.62, 0.72),
    "F": (0.70, 0.74),
    "G": (0.48, 0.54),
    "H": (0.40, 0.56),
    "I": (0.32, 0.56),
    "J": (0.24, 0.56),
    "K": (0.16, 0.56),
    "L": (0.46, 0.40),
    "M": (0.54, 0.32),
    "N": (0.62, 0.24),
    "O": (0.72, 0.20),
    "P": (0.16, 0.24),
    "Q": (0.28, 0.44),
    "R": (0.26, 0.26),
}
