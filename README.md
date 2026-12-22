# Gandeiro — O Relevo

Simulador por turnos semanales de una explotación de vacuno de leche gallega, basado en
el ciclo SAGA03 (Ganadería y Asistencia en Sanidad Animal).

Heredas la granja familiar: 20 vacas, un prado, una sala de ordeño y un hórreo.
Cada semana decides a quién inseminar, a quién secar, cuándo llamar a la veterinaria y
qué ración dar; después la simulación avanza y aparecen partos, repeticiones de celo o mastitis.

## Windows 11

1. Descomprime la carpeta, por ejemplo en `C:\Proyectos\gandeiro`.
2. Doble clic en `instalar.bat`: instala uv (con winget), Python 3.12, pygame-ce y pasa los tests.
3. Doble clic en `jugar.bat`.

Otros: `tests.bat` ejecuta los tests; `crear_exe.bat` genera `dist\Gandeiro.exe`, un único
ejecutable que funciona en cualquier Windows 10/11 sin instalar Python.

## Linux / terminal

    uv sync
    uv run gandeiro
    uv run pytest
    uv run gandeiro --captura captura.png --semanas 5   # captura sin ventana

## Controles

| Tecla / botón | Acción |
|---|---|
| Clic en una vaca | Ver su ficha |
| `Espacio` / «Avanzar semana» | Avanza la simulación 7 días |
| `Tab` | Siguiente vaca |
| `R` / «Rebaño» | Tabla del rebaño con filtros, orden y acciones por vaca |
| `T` / «Tarefas» | Tareas de la semana por prioridad y calendario de 8 semanas |
| `G` / «Granxa» | Parcelas, instalaciones e inventario |
| `F9` / «Partida» | Guardar, cargar o empezar una partida nueva |
| `F5` | Guardado rápido en «Partida 1» |
| `Esc` | Cierra el panel abierto (o sale del juego, con autoguardado) |

## Partidas guardadas

El juego se autoguarda cada 4 semanas y al salir. Además hay tres ranuras manuales.

- Windows: `%APPDATA%\Gandeiro\partidas`
- Linux: `~/.local/share/gandeiro/partidas`

Para empezar directamente con una partida: `uv run gandeiro --cargar 1` (o `auto`, `2`, `3`).
La ventana se puede redimensionar; el juego se escala manteniendo la proporción.

## Estructura

    gandeiro/
    ├── instalar.bat  jugar.bat  tests.bat  crear_exe.bat
    ├── pyproject.toml  .python-version  README.md
    ├── scripts/
    │   ├── instalar.ps1     instalación de uv y dependencias
    │   ├── crear_exe.ps1    empaquetado con PyInstaller
    │   └── lanzador.py      entrada del .exe
    ├── src/gandeiro/
    │   ├── __main__.py      arranque (DPI de Windows, argumentos)
    │   ├── datos/           parámetros técnicos en JSON
    │   ├── motor/           simulación pura, sin pygame
    │   └── interfaz/        pygame-ce: escena animada y paneles
    └── tests/
