"""Cargador y limpiador estricto del dataset Excel de Ciudad Bicentenario."""

from __future__ import annotations

import math
import re
from pathlib import Path

import openpyxl

from src.config.constants import NODE_COORDS, SINK_NODE_ID
from src.models.entities import (
    DrainageBasin,
    NetworkDataset,
    Node,
    Pipe,
    PrecipitationScenario,
)

_PIPE_ID_PATTERN = re.compile(r"^P\d+$")
_INTENSITY_PATTERN = re.compile(r"[-+]?\d+(?:[.,]\d+)?")
_INT_FLOAT_STR_PATTERN = re.compile(r"^(\d+)\.0+$")
_EXPECTED_SOURCES = frozenset({"1", "6", "9", "17", "18", "19", "20", "27"})


class DatasetLoadError(Exception):
    """Error lanzado cuando el archivo Excel falta, está corrupto o es inválido."""


class DatasetLoader:
    """Lee y limpia los datos hidráulicos desde el libro Excel del proyecto."""

    def __init__(self, filepath: str | Path) -> None:
        self.filepath = Path(filepath)

    def load(self) -> NetworkDataset:
        """Carga el libro Excel y retorna un NetworkDataset validado y limpio."""
        if not self.filepath.exists():
            raise DatasetLoadError(
                f"No se encontró el archivo del dataset: {self.filepath}"
            )

        try:
            # data_only=True lee los valores ya evaluados de las formulas en Excel.
            wb = openpyxl.load_workbook(self.filepath, data_only=True)
        except Exception as exc:
            raise DatasetLoadError(
                f"No se pudo abrir el libro Excel '{self.filepath}': {exc}"
            ) from exc

        try:
            source_ids = self._load_sources(wb)
            sink_ids = self._load_sinks(wb)
            pipes = self._load_pipes(wb)
            basin = self._load_basin(wb)
            scenarios = self._load_scenarios(wb)
        finally:
            wb.close()

        if SINK_NODE_ID not in sink_ids:
            raise DatasetLoadError(
                f"El sumidero obligatorio '{SINK_NODE_ID}' no está presente en Sinks(s)."
            )

        missing_sources = sorted(_EXPECTED_SOURCES - set(source_ids))
        if missing_sources:
            raise DatasetLoadError(
                f"Faltan fuentes obligatorias en Source(s): {', '.join(missing_sources)}"
            )

        nodes = self._build_nodes(source_ids, sink_ids, pipes)
        return NetworkDataset(
            nodes=nodes,
            pipes=pipes,
            source_ids=source_ids,
            sink_ids=sink_ids,
            basin=basin,
            scenarios=scenarios,
        )

    @staticmethod
    def _normalize_id(value: object) -> str:
        """Normaliza identificadores de nodos (enteros, floats enteros y letras)."""
        if value is None or isinstance(value, bool):
            return ""
        if isinstance(value, int):
            return str(value)
        if isinstance(value, float):
            if math.isnan(value) or math.isinf(value):
                return ""
            if value.is_integer():
                return str(int(value))
            return str(value).strip().upper()

        text = str(value).strip().upper()
        if not text:
            return ""
        # Evita sufijos ".0" en IDs numericos leidos como texto o float desde Excel.
        match = _INT_FLOAT_STR_PATTERN.fullmatch(text)
        if match:
            return match.group(1)
        return text

    @staticmethod
    def _parse_intensity(value: object) -> tuple[float, str]:
        """Extrae el valor numérico (>= 0) y el texto original de una intensidad."""
        if value is None or isinstance(value, bool):
            raise DatasetLoadError(f"Valor de intensidad nulo o inválido: {value!r}")

        if isinstance(value, (int, float)):
            num = float(value)
            if math.isnan(num) or math.isinf(num) or num < 0:
                raise DatasetLoadError(f"Intensidad numérica inválida: {value!r}")
            return num, str(value)

        raw = str(value).strip()
        # Extrae el valor numerico de cadenas como "10 mm/h" o "100 mm/h".
        match = _INTENSITY_PATTERN.search(raw)
        if not match:
            raise DatasetLoadError(
                f"No se pudo extraer un valor numérico de intensidad: {value!r}"
            )
        num = float(match.group(0).replace(",", "."))
        if num < 0:
            raise DatasetLoadError(f"La intensidad no puede ser negativa: {value!r}")
        return num, raw

    @staticmethod
    def _to_float(value: object) -> float | None:
        """Convierte un valor de celda a float válido, o None si no es numérico."""
        if value is None or isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            num = float(value)
            return None if (math.isnan(num) or math.isinf(num)) else num
        text = str(value).strip().replace(",", ".")
        if not text:
            return None
        try:
            num = float(text)
        except ValueError:
            return None
        return None if (math.isnan(num) or math.isinf(num)) else num

    @staticmethod
    def _get_sheet(wb, candidates: list[str]):
        """Obtiene una hoja buscando coincidencia exacta o insensible a mayúsculas."""
        for name in candidates:
            if name in wb.sheetnames:
                return wb[name]

        normalized_map = {s.strip().lower(): s for s in wb.sheetnames}
        for name in candidates:
            key = name.strip().lower()
            if key in normalized_map:
                return wb[normalized_map[key]]

        raise DatasetLoadError(
            f"Falta la hoja obligatoria '{candidates[0]}' en '{wb.sheetnames}'."
        )

    @staticmethod
    def _normalize_header(value: object) -> str:
        """Normaliza texto de encabezado para mapeo tolerante."""
        if value is None:
            return ""
        return " ".join(str(value).strip().lower().split())

    def _load_node_id_list(
        self, wb, sheet_candidates: list[str], header_tokens: set[str]
    ) -> list[str]:
        """Carga una lista de IDs de nodos desde una hoja de una columna."""
        ws = self._get_sheet(wb, sheet_candidates)
        ids: list[str] = []
        seen: set[str] = set()

        for row in ws.iter_rows(values_only=True):
            first_non_empty = next((cell for cell in row if cell is not None), None)
            if first_non_empty is None:
                continue
            normalized = self._normalize_id(first_non_empty)
            if not normalized or normalized in header_tokens:
                continue
            if normalized not in seen:
                seen.add(normalized)
                ids.append(normalized)

        return ids

    def _load_sources(self, wb) -> list[str]:
        """Carga los IDs de las fuentes desde la hoja Source(s)."""
        headers = {
            "SOURCE",
            "SOURCES",
            "SOURCE(S)",
            "NODE",
            "NODES",
            "NODE(S)",
            "ID",
            "FUENTE",
        }
        sources = self._load_node_id_list(wb, ["Source(s)", "Sources(s)"], headers)
        if not sources:
            raise DatasetLoadError("No se encontraron fuentes en la hoja 'Source(s)'.")
        return sources

    def _load_sinks(self, wb) -> list[str]:
        """Carga los IDs de los sumideros desde la hoja Sinks(s) / Sink(s)."""
        headers = {
            "SINK",
            "SINKS",
            "SINK(S)",
            "SINKS(S)",
            "NODE",
            "NODES",
            "NODE(S)",
            "ID",
            "SUMIDERO",
        }
        sinks = self._load_node_id_list(wb, ["Sinks(s)", "Sink(s)"], headers)
        if not sinks:
            raise DatasetLoadError("No se encontraron sumideros en la hoja 'Sinks(s)'.")
        return sinks

    def _load_pipes(self, wb) -> list[Pipe]:
        """Carga y limpia las tuberías válidas (P1..P59) desde la hoja Pipe(s)."""
        ws = self._get_sheet(wb, ["Pipe(s)", "Pipes(s)", "Pipes"])
        rows = list(ws.iter_rows(values_only=True))

        header_idx: int | None = None
        col_map: dict[str, int] = {}

        alias_to_field = {
            "pipe": "pipe_id",
            "from(i)": "from_node",
            "from (i)": "from_node",
            "from": "from_node",
            "to(i)": "to_node",
            "to (i)": "to_node",
            "to": "to_node",
            "diameter (in)": "diameter_in",
            "diameter(in)": "diameter_in",
            "diam (in)": "diameter_in",
            "⌀ (in)": "diameter_in",
            "⌀(in)": "diameter_in",
            "diameter (m)": "diameter_m",
            "diameter(m)": "diameter_m",
            "diam (m)": "diameter_m",
            "⌀ (m)": "diameter_m",
            "⌀(m)": "diameter_m",
            "n": "manning_n",
            "manning": "manning_n",
            "manning n": "manning_n",
            "manning's n": "manning_n",
            "slope": "slope",
            "s": "slope",
            "q": "q_max",
            "qmax": "q_max",
            "q (m3/s)": "q_max",
            # El Excel original contiene el typo "Lenght (m)"; se aceptan ambas variantes.
            "lenght (m)": "length_m",
            "length (m)": "length_m",
            "lenght(m)": "length_m",
            "length(m)": "length_m",
            "lenght": "length_m",
            "length": "length_m",
            "ok": "status_ok",
            "status": "status_ok",
        }

        for idx, row in enumerate(rows):
            normalized_cells = [self._normalize_header(c) for c in row]
            if "pipe" in normalized_cells:
                header_idx = idx
                for col_i, h in enumerate(normalized_cells):
                    field = alias_to_field.get(h)
                    if field and field not in col_map:
                        col_map[field] = col_i
                break

        required_fields = {
            "pipe_id",
            "from_node",
            "to_node",
            "diameter_in",
            "diameter_m",
            "manning_n",
            "slope",
            "q_max",
            "length_m",
        }
        if header_idx is None or not required_fields.issubset(col_map):
            missing = sorted(required_fields - set(col_map))
            raise DatasetLoadError(
                f"Encabezados inválidos o faltantes en 'Pipe(s)': {', '.join(missing)}"
            )

        note_col: int | None = None
        if "status_ok" in col_map:
            candidate_col = col_map["status_ok"] + 1
            if candidate_col not in col_map.values():
                note_col = candidate_col

        pipes: list[Pipe] = []
        seen_ids: set[str] = set()

        for row in rows[header_idx + 1 :]:
            if not row or col_map["pipe_id"] >= len(row):
                continue

            pipe_id = self._normalize_id(row[col_map["pipe_id"]])
            # Descarta filas basura al final de Pipe(s): totales, filas vacias y URLs.
            if not _PIPE_ID_PATTERN.fullmatch(pipe_id):
                continue

            from_node = self._normalize_id(row[col_map["from_node"]])
            to_node = self._normalize_id(row[col_map["to_node"]])
            if not from_node or not to_node:
                continue

            diameter_in = self._to_float(row[col_map["diameter_in"]])
            diameter_m = self._to_float(row[col_map["diameter_m"]])
            manning_n = self._to_float(row[col_map["manning_n"]])
            slope = self._to_float(row[col_map["slope"]])
            q_max = self._to_float(row[col_map["q_max"]])
            length_m = self._to_float(row[col_map["length_m"]])

            if any(
                v is None or v <= 0
                for v in (diameter_in, diameter_m, manning_n, slope, q_max, length_m)
            ):
                continue

            if pipe_id in seen_ids:
                raise DatasetLoadError(f"ID de tubería duplicado en 'Pipe(s)': {pipe_id}")
            seen_ids.add(pipe_id)

            status_ok = "OK"
            if "status_ok" in col_map and col_map["status_ok"] < len(row):
                raw_status = row[col_map["status_ok"]]
                if raw_status is not None and str(raw_status).strip():
                    status_ok = str(raw_status).strip()

            note = ""
            if note_col is not None and note_col < len(row):
                raw_note = row[note_col]
                if raw_note is not None and str(raw_note).strip():
                    note = str(raw_note).strip()

            pipes.append(
                Pipe(
                    pipe_id=pipe_id,
                    from_node=from_node,
                    to_node=to_node,
                    diameter_in=round(float(diameter_in), 2),
                    diameter_m=float(diameter_m),
                    manning_n=float(manning_n),
                    slope=float(slope),
                    # q_max se conserva intacto desde la columna Q sin recalcular Manning.
                    q_max=float(q_max),
                    length_m=float(length_m),
                    status_ok=status_ok,
                    note=note,
                )
            )

        if not pipes:
            raise DatasetLoadError("No se encontraron tuberías válidas en 'Pipe(s)'.")

        return pipes

    def _load_basin(self, wb) -> DrainageBasin:
        """Carga el coeficiente de escorrentía (C) y el área (ha) de la cuenca."""
        ws = self._get_sheet(wb, ["Drainage Basin"])
        rows = list(ws.iter_rows(values_only=True))

        runoff_c: float | None = None
        area_ha: float | None = None

        # Estrategia 1: Formato clave-valor en filas
        for row in rows:
            cells = [c for c in row if c is not None]
            if len(cells) < 2:
                continue
            for i in range(len(row) - 1):
                label = self._normalize_header(row[i])
                val = self._to_float(row[i + 1])
                if val is None:
                    continue
                if runoff_c is None and (
                    "runoff" in label or "coef" in label or label == "c"
                ):
                    runoff_c = val
                elif area_ha is None and ("area" in label or "ha" in label or label == "a"):
                    area_ha = val

        # Estrategia 2: Formato tabular (fila de encabezados + fila de valores)
        if runoff_c is None or area_ha is None:
            for r_idx, row in enumerate(rows[:-1]):
                headers = [self._normalize_header(c) for c in row]
                c_col = next(
                    (
                        i
                        for i, h in enumerate(headers)
                        if "runoff" in h or "coef" in h or h == "c"
                    ),
                    None,
                )
                a_col = next(
                    (
                        i
                        for i, h in enumerate(headers)
                        if "area" in h or "ha" in h or h == "a"
                    ),
                    None,
                )
                if c_col is not None and a_col is not None:
                    next_row = rows[r_idx + 1]
                    c_val = self._to_float(next_row[c_col]) if c_col < len(next_row) else None
                    a_val = self._to_float(next_row[a_col]) if a_col < len(next_row) else None
                    if c_val is not None and a_val is not None:
                        runoff_c = c_val
                        area_ha = a_val
                        break

        if runoff_c is None or area_ha is None or runoff_c <= 0 or area_ha <= 0:
            raise DatasetLoadError(
                "No se pudieron extraer valores válidos de C y Área en 'Drainage Basin'."
            )

        return DrainageBasin(runoff_coefficient=runoff_c, area_ha=area_ha)

    def _load_scenarios(self, wb) -> list[PrecipitationScenario]:
        """Carga y limpia los escenarios de precipitación."""
        ws = self._get_sheet(wb, ["Precipitation Scenarios"])
        rows = list(ws.iter_rows(values_only=True))

        header_idx: int | None = None
        col_map: dict[str, int] = {}

        for idx, row in enumerate(rows):
            headers = [self._normalize_header(c) for c in row]
            if any("intensity" in h or "intensidad" in h for h in headers):
                header_idx = idx
                for col_i, h in enumerate(headers):
                    if "scenario" in h or h == "id" or h == "#":
                        col_map.setdefault("scenario_id", col_i)
                    elif "intensity" in h or "intensidad" in h:
                        col_map.setdefault("intensity", col_i)
                    elif "condition" in h or "condicion" in h or "description" in h:
                        col_map.setdefault("condition", col_i)
                break

        if header_idx is None or "intensity" not in col_map:
            raise DatasetLoadError(
                "No se encontró la columna 'Intensity' en 'Precipitation Scenarios'."
            )

        scenarios: list[PrecipitationScenario] = []
        for row in rows[header_idx + 1 :]:
            if not row or all(c is None or str(c).strip() == "" for c in row):
                continue

            int_col = col_map["intensity"]
            if int_col >= len(row) or row[int_col] is None or str(row[int_col]).strip() == "":
                continue

            intensity_mm_h, intensity_raw = self._parse_intensity(row[int_col])

            scenario_id = len(scenarios) + 1
            if "scenario_id" in col_map and col_map["scenario_id"] < len(row):
                parsed_id = self._to_float(row[col_map["scenario_id"]])
                if parsed_id is not None and parsed_id.is_integer() and parsed_id > 0:
                    scenario_id = int(parsed_id)

            condition = ""
            if "condition" in col_map and col_map["condition"] < len(row):
                raw_cond = row[col_map["condition"]]
                if raw_cond is not None:
                    condition = str(raw_cond).strip()

            scenarios.append(
                PrecipitationScenario(
                    scenario_id=scenario_id,
                    intensity_mm_h=intensity_mm_h,
                    intensity_raw=intensity_raw,
                    condition=condition,
                )
            )

        if not scenarios:
            raise DatasetLoadError(
                "No se encontraron escenarios válidos en 'Precipitation Scenarios'."
            )

        return scenarios

    def _build_nodes(
        self, source_ids: list[str], sink_ids: list[str], pipes: list[Pipe]
    ) -> list[Node]:
        """Construye la lista única de nodos con su tipo y coordenadas."""
        source_set = set(source_ids)
        sink_set = set(sink_ids)

        ordered_ids: list[str] = []
        seen: set[str] = set()

        def _add(node_id: str) -> None:
            if node_id not in seen:
                seen.add(node_id)
                ordered_ids.append(node_id)

        for nid in source_ids:
            _add(nid)
        for nid in sink_ids:
            _add(nid)
        for pipe in pipes:
            _add(pipe.from_node)
            _add(pipe.to_node)

        nodes: list[Node] = []
        for nid in ordered_ids:
            if nid in source_set:
                node_type = "source"
            elif nid in sink_set:
                node_type = "sink"
            else:
                node_type = "manhole"
            x, y = NODE_COORDS.get(nid, (0.5, 0.5))
            nodes.append(Node(node_id=nid, node_type=node_type, x=x, y=y))

        return nodes
