"""Pruebas unitarias del cálculo (los mismos 8 casos de la Actividad 4)."""
from datetime import date, time

import pytest

from piggi.calculadora import CalculadoraHorasExtra

SALARIO = 2_100_000   # hora ordinaria = 2.100.000 / 210 = 10.000


@pytest.mark.parametrize("caso, fecha, inicio, fin, esperado", [
    ("CP-01 martes 2 HED", date(2026, 11, 3), time(17), time(19), 25_000),
    ("CP-02 miércoles 2 HEN", date(2026, 11, 4), time(19), time(21), 35_000),
    ("CP-03 jueves 1 HED + 1 HEN", date(2026, 11, 5), time(18), time(20), 30_000),
    ("CP-04 domingo 2 HEDDF", date(2026, 11, 8), time(8), time(10), 43_000),
    ("CP-05 domingo 2 HENDF", date(2026, 11, 8), time(22), time(0), 53_000),
    ("CP-06 festivo 16 nov", date(2026, 11, 16), time(15), time(17), 43_000),
    ("CP-07 sábado a domingo", date(2026, 11, 7), time(23), time(1), 44_000),
    ("CP-08 45 minutos", date(2026, 11, 6), time(17, 30), time(18, 15), 9_375),
])
def test_casos_de_prueba(caso, fecha, inicio, fin, esperado):
    resultado = CalculadoraHorasExtra().calcular(SALARIO, fecha, inicio, fin)
    assert resultado.total == esperado, caso


def test_valor_hora_usa_divisor_210():
    assert CalculadoraHorasExtra().valor_hora_ordinaria(SALARIO) == 10_000


def test_salario_invalido_lanza_error():
    with pytest.raises(ValueError):
        CalculadoraHorasExtra().valor_hora_ordinaria(0)


def test_detalle_separa_tipos_de_hora():
    resultado = CalculadoraHorasExtra().calcular(SALARIO, date(2026, 12, 3), time(18), time(20))
    assert [d.tipo for d in resultado.detalle] == ["HED", "HEN"]
    assert resultado.total_horas == 2


def test_recargos_configurables():
    """Simula el cambio de ley de julio de 2027 (dominical al 100 %)."""
    recargos_2027 = {"HED": 0.25, "HEN": 0.75, "HEDDF": 1.25, "HENDF": 1.75}
    resultado = CalculadoraHorasExtra(recargos=recargos_2027).calcular(SALARIO, date(2026, 11, 8), time(8), time(10))
    assert resultado.total == 45_000
