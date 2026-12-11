# Piggi · Implementación en Python (Actividad 6)

Sistema de gestión de horas extras programado con **Python 3 + Flask + SQLite**, siguiendo el paradigma orientado a objetos. Es la transcripción del prototipo funcional de la Actividad 4 (carpeta raíz de este repositorio) a un lenguaje orientado a objetos, con la misma interfaz.

Proyecto de Software · Corporación Universitaria Iberoamericana · Autora: Yeni Daniela Echeverry Bohórquez.

## Requisitos
- Python 3.10 o superior (https://www.python.org/downloads/)
- Git (opcional)

## Instalación y ejecución
```bash
git clone https://github.com/Migox123/PIGGI-PROTOTIPO.git
cd PIGGI-PROTOTIPO/implementacion-python
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
python app.py                    # abre http://127.0.0.1:5000
```
La primera vez se crea la base de datos `datos/piggi.db` con datos de demostración.

## Usuarios de prueba (contraseña `piggi123`)
| Rol | Correo |
|---|---|
| Empleado | empleado@piggi.co |
| Supervisor | supervisor@piggi.co |
| Administrador | admin@piggi.co |

## Pruebas automatizadas
```bash
python -m pytest -v
```

## Estructura
```
app.py                 Capa web (rutas Flask, sesión, permisos, CSRF)
piggi/config.py        Constantes legales (42 h, divisor 210, recargos, festivos)
piggi/modelos.py       Clases de dominio: Usuario, SolicitudHoras, Intervalo, enums
piggi/calculadora.py   CalculadoraHorasExtra (clasificación minuto a minuto)
piggi/repositorios.py  Persistencia SQLite con consultas parametrizadas
piggi/servicios.py     Reglas de negocio: autenticación, solicitudes, reportes, usuarios
piggi/seguridad.py     Contraseñas con scrypt y token CSRF
piggi/contenedor.py    Inyección de dependencias
templates/, static/    Interfaz (misma guía visual del prototipo)
tests/                 35 pruebas con pytest
```
