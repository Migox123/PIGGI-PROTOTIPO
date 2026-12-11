"""Constantes de configuración y parámetros legales de Piggi.

Todas las reglas laborales se concentran en este módulo para que un cambio de
ley (por ejemplo, el recargo dominical del 100 % que empieza en julio de 2027)
se haga modificando un solo valor, sin tocar la lógica del cálculo.
"""
from datetime import date
from types import MappingProxyType

# ---------------------------------------------------------------------------
# Jornada laboral (Ley 2101 de 2021: 42 horas semanales desde el 15/07/2026)
# ---------------------------------------------------------------------------
HORAS_SEMANALES: int = 42
DIVISOR_MENSUAL: int = 210          # (42 / 6) * 30 -> horas ordinarias al mes

# Jornada nocturna: 7:00 p. m. a 6:00 a. m. (Ley 2466 de 2025, art. 10)
HORA_INICIO_NOCTURNA: int = 19
HORA_FIN_NOCTURNA: int = 6

# ---------------------------------------------------------------------------
# Recargos sobre la hora ordinaria (CST art. 168 y Ley 2466 de 2025, art. 14)
# MappingProxyType vuelve el diccionario de solo lectura: nadie puede
# cambiar un porcentaje por accidente en tiempo de ejecución.
# ---------------------------------------------------------------------------
RECARGO_DOMINICAL_FESTIVO: float = 0.90   # vigente desde el 1 de julio de 2026

RECARGOS = MappingProxyType({
    "HED": 0.25,                                  # Hora extra diurna
    "HEN": 0.75,                                  # Hora extra nocturna
    "HEDDF": 0.25 + RECARGO_DOMINICAL_FESTIVO,    # Extra diurna dominical/festiva
    "HENDF": 0.75 + RECARGO_DOMINICAL_FESTIVO,    # Extra nocturna dominical/festiva
})

NOMBRES_TIPO_HORA = MappingProxyType({
    "HED": "Extra diurna",
    "HEN": "Extra nocturna",
    "HEDDF": "Extra diurna dominical/festiva",
    "HENDF": "Extra nocturna dominical/festiva",
})

# Límites legales de trabajo suplementario (CST art. 22, Ley 50 de 1990)
LIMITE_DIARIO_HORAS_EXTRA: int = 2
LIMITE_SEMANAL_HORAS_EXTRA: int = 12
MAXIMO_HORAS_POR_REGISTRO: int = 12

# Salario mínimo 2026 (Decreto de salario mínimo 2026)
SALARIO_MINIMO_2026: int = 1_750_905

# Festivos de Colombia 2026 (Ley 51 de 1983 - Ley Emiliani)
FESTIVOS_2026 = frozenset(date.fromisoformat(f) for f in (
    "2026-01-01", "2026-01-12", "2026-03-23", "2026-04-02", "2026-04-03",
    "2026-05-01", "2026-05-18", "2026-06-08", "2026-06-15", "2026-06-29",
    "2026-07-20", "2026-08-07", "2026-08-17", "2026-10-12", "2026-11-02",
    "2026-11-16", "2026-12-08", "2026-12-25",
))

# ---------------------------------------------------------------------------
# Aplicación
# ---------------------------------------------------------------------------
LONGITUD_MINIMA_MOTIVO: int = 5
LONGITUD_MINIMA_COMENTARIO_RECHAZO: int = 5
NOMBRE_BASE_DATOS: str = "piggi.db"
