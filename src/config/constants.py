"""Constantes hidráulicas, de simulación y visualización para Ciudad Bicentenario SWMM."""

from __future__ import annotations

# Coeficiente de conversion del metodo racional Q = 0.00278 * C * I * A (m3/s).
RATIONAL_COEFFICIENT: float = 0.00278
# Sumidero unico de la red (PTAR Punta Canoa).
SINK_NODE_ID: str = "31"
DEFAULT_DURATION_MINUTES: int = 60
DEFAULT_TIME_STEP_MINUTES: int = 1
DEFAULT_DRY_WEATHER_FLOW_M3S: float = 0.0

# Escala oficial de 5 niveles de utilizacion respecto a Q_max.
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

# Coordenadas normalizadas (x, y) en [0.0, 1.0] con x de izquierda a derecha
# y y de arriba hacia abajo, replicando la cuadricula sin cruces del Anexo 2.
NODE_COORDS: dict[str, tuple[float, float]] = {
    # Fila 1 (superior)
    "Q": (0.34, 0.05),
    "6": (0.45, 0.05),
    "R": (0.56, 0.05),
    # Fila 2
    "O": (0.34, 0.13),
    "P": (0.56, 0.13),
    # Fila 3
    "5": (0.34, 0.21),
    "N": (0.45, 0.21),
    "7": (0.56, 0.21),
    "8": (0.78, 0.21),
    "9": (0.94, 0.21),
    # Fila 4
    "26": (0.34, 0.30),
    "25": (0.45, 0.30),
    "M": (0.56, 0.30),
    # Fila 5
    "24": (0.34, 0.40),
    "J": (0.45, 0.40),
    "23": (0.56, 0.40),
    "K": (0.78, 0.40),
    "L": (0.94, 0.40),
    # Fila 6
    "G": (0.27, 0.48),
    "H": (0.45, 0.48),
    "I": (0.56, 0.48),
    # Fila 7
    "3": (0.36, 0.57),
    "F": (0.45, 0.57),
    "12": (0.56, 0.57),
    "11": (0.78, 0.57),
    "10": (0.94, 0.57),
    # Fila 8 (troncal PTAR)
    "31": (0.06, 0.67),
    "29": (0.16, 0.67),
    "30": (0.27, 0.67),
    "D": (0.36, 0.67),
    "E": (0.56, 0.67),
    # Fila 9
    "C": (0.16, 0.76),
    "22": (0.56, 0.75),
    "15": (0.94, 0.75),
    # Fila 10
    "1": (0.16, 0.86),
    "27": (0.27, 0.86),
    "13": (0.45, 0.85),
    "21": (0.56, 0.85),
    "14": (0.78, 0.85),
    # Fila 11
    "A": (0.45, 0.91),
    "B": (0.56, 0.91),
    "16": (0.94, 0.91),
    # Fila 12 (fuentes sur)
    "19": (0.45, 0.97),
    "20": (0.56, 0.97),
    "18": (0.78, 0.97),
    "17": (0.94, 0.97),
}
