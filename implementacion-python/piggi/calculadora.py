"""Cálculo de horas extras según la normativa colombiana vigente (dic. 2026)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Iterable, Mapping

from . import config
from .modelos import DetalleCalculo, Intervalo, ResultadoCalculo

UN_MINUTO = timedelta(minutes=1)
TIPOS_HORA = ("HED", "HEN", "HEDDF", "HENDF")


class CalculadoraHorasExtra:
    """Clasifica el tiempo trabajado y calcula el valor a pagar.

    Recorre el intervalo minuto a minuto: así un turno de 6:00 p. m. a
    8:00 p. m. queda dividido en una hora diurna y una nocturna, y un turno
    que pasa del sábado al domingo toma el recargo dominical solo desde la
    medianoche.
    """

    def __init__(self,
                 recargos: Mapping[str, float] = config.RECARGOS,
                 festivos: Iterable[date] = config.FESTIVOS_2026,
                 divisor_mensual: int = config.DIVISOR_MENSUAL) -> None:
        self._recargos = recargos
        self._festivos = frozenset(festivos)
        self._divisor = divisor_mensual

    # ----------------------------------------------------------------- reglas
    def valor_hora_ordinaria(self, salario_mensual: int) -> float:
        if salario_mensual <= 0:
            raise ValueError("El salario debe ser mayor que cero.")
        return salario_mensual / self._divisor

    def es_dominical_o_festivo(self, momento: datetime) -> bool:
        return momento.weekday() == 6 or momento.date() in self._festivos

    @staticmethod
    def es_nocturno(momento: datetime) -> bool:
        hora = momento.hour
        return hora >= config.HORA_INICIO_NOCTURNA or hora < config.HORA_FIN_NOCTURNA

    def tipo_de_hora(self, momento: datetime) -> str:
        nocturno = self.es_nocturno(momento)
        if self.es_dominical_o_festivo(momento):
            return "HENDF" if nocturno else "HEDDF"
        return "HEN" if nocturno else "HED"

    # ---------------------------------------------------------------- cálculo
    def clasificar(self, intervalo: Intervalo) -> dict[str, float]:
        """Devuelve las horas trabajadas en cada uno de los cuatro tipos."""
        minutos = dict.fromkeys(TIPOS_HORA, 0)
        momento = intervalo.inicio
        while momento < intervalo.fin:
            minutos[self.tipo_de_hora(momento)] += 1
            momento += UN_MINUTO
        return {tipo: cantidad / 60 for tipo, cantidad in minutos.items()}

    def calcular(self, salario_mensual: int, fecha: date,
                 hora_inicio: time, hora_fin: time) -> ResultadoCalculo:
        """Calcula el valor de un registro de horas extras."""
        valor_hora = self.valor_hora_ordinaria(salario_mensual)
        intervalo = Intervalo.desde_horas(fecha, hora_inicio, hora_fin)
        resultado = ResultadoCalculo(valor_hora=round(valor_hora))
        for tipo, horas in self.clasificar(intervalo).items():
            if horas == 0:
                continue
            factor = 1 + self._recargos[tipo]
            resultado.detalle.append(DetalleCalculo(
                tipo=tipo,
                nombre=config.NOMBRES_TIPO_HORA[tipo],
                horas=horas,
                factor=factor,
                valor=round(horas * valor_hora * factor),
            ))
        return resultado
