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
| `G` / «Granxa» | Almacén, pastoreo, compras, parcelas (ensilar, maíz) e instalaciones |
| «Sanidade» | Calidad de la leche, control lechero, saneamiento y prevención |
| «Contas» | Patrimonio, banco y ayudas, inversiones, trabajo y personal |
| `O` / etiqueta del capítulo | Campaña: capítulos, objetivos y estrellas |
| `F9` / «Partida» | Guardar, cargar o empezar una partida nueva |
| `F5` | Guardado rápido en «Partida 1» |
| `Esc` | Cierra el panel abierto (o sale del juego, con autoguardado) |

## Cómo se juega la reproducción

- **Celo**: cada vaca apta sale en celo cada 21 días. Solo se puede inseminar esa semana, y
  alrededor de un 30 % de los celos son silentes (no se ven). Un celo sin aprovechar son 21 días perdidos.
- **Condición corporal (CC, 1-5)**: las vacas pierden condición al inicio de la lactación y engordan
  en el periodo seco si la ración no se controla. Por debajo de 2,5 cuesta que queden gestantes y por
  debajo de 2,25 no salen en celo; por encima de 4 al parto hay más partos difíciles. La zona ideal
  (2,75-3,5) aparece marcada en verde.
- **Raciones**: «Ordeño: ración alta» frena la pérdida de condición (cuesta más); «Secas: controlada»
  evita que engorden.
- **Terneras**: la mitad de los partos son hembras. Puedes criarla (entra en la recría y será
  novilla; la primera IA es a los 15 meses) o venderla. Si no decides esa semana, se vende sola.
  Criar cuesta dinero durante dos años, pero hace crecer el rebaño.
- **Agua**: los bebederos se rellenan solos; si el rebaño crece más de lo que cubren, hay que
  construir otro.

## El campo y las estaciones

- **Tiempo semanal gallego**: sol, nubes, chuvia, onda de calor o xeada, con probabilidades
  según la estación. Se ve en la granja (lluvia, escarcha, colores de cada estación) y en la
  etiqueta de arriba a la izquierda.
- **Raciones en kilos**: cada vaca come pienso (kg) y forraje (kg de materia seca). El forraje
  sale primero del prado (pastoreo, de marzo a noviembre), luego del silo y por último del
  forraje comprado. Si algo se acaba, la compra automática lo repone con un 20 % de recargo
  (se puede desactivar).
- **Precios de mercado**: el forraje es caro en invierno y barato en verano; compensa llenar el
  almacén antes del invierno.
- **Parcelas**: el prado crece mucho en primavera, poco en verano si no llueve y casi nada en
  invierno. Ensila la hierba cuando pase la marca (1.800 kg MS/ha). El maíz se siembra en
  abril o mayo, tarda unas 20 semanas y hay que cosecharlo antes de diciembre. Con lluvia no se
  puede segar ni cosechar. Tras el maíz queda rastrojo, que en marzo vuelve a ser prado.
- **Comprar tierra** cuesta mucho, pero reduce el forraje que hay que comprar; se amortiza en
  unos 5-6 años.

## Sanidad, calidad y cuentas

- **Calidad de la leche**: cada semana se analiza el tanque (células somáticas y bacterias).
  Por debajo de 200.000 células y 30.000 bacterias la industria paga una prima; por encima de
  los límites legales (400.000 y 100.000, media de 3 meses) penaliza, avisa y, a la cuarta
  semana seguida, deja de recoger la leche una semana.
- **Mastitis subclínica**: no da síntomas, solo sube las células. Se descubre con el
  **control lechero** (3 € por vaca). Tratarla funciona 7 de cada 10 veces; si falla, es
  crónica: sécala (el tratamiento de secado suele curarla) o véndela.
- **Saneamiento oficial**: cada año en marzo, prueba de tuberculosis y brucelosis. Un positivo
  supone sacrificio con indemnización del 60 %, calificación suspendida y 8 semanas de
  inmovilización (solo se puede vender a matadero) hasta repetir la prueba. El pastoreo sin
  cercado aumenta el riesgo (fauna salvaje).
- **Prevención**: rutina de ordeño completa (menos mastitis y bacterias), plan vacunal
  IBR/BVD y bioseguridad (vado sanitario, vestuario y cercado) reducen brotes y positivos.
- **Inspecciones por sorpresa** de bienestar animal: multas por superpoblación, vacas
  desnutridas, falta de agua, enfermas sin tratar o hambre.
- **Vender vacas**: desde la tabla del rebaño, con doble clic de confirmación.
- **Contas**: patrimonio (caja, rebaño, tierras, almacén e instalaciones), su evolución y las
  últimas semanas.

## Campaña «O Relevo» y economía

- **Modo campaña** (por defecto en una partida nueva): cuatro capítulos en tres años, cada uno
  con cuatro objetivos (caja, gestantes, forraje propio, células, saneamiento, patrimonio,
  inversiones, trabajo sostenible…). Cada capítulo da de 0 a 3 estrellas; al final, un
  veredicto sobre 12. Si cumples el plan del primer invierno, la Xunta concede 20.000 € de ayuda
  a la incorporación de jóvenes ganaderos. La etiqueta de arriba a la derecha (o la tecla `O`)
  abre el panel de la campaña.
- **Preguntas del temario SAGA03**: 52 preguntas reales de los exámenes de la guía de estudio
  (MP1274, MP1275, MP1278, MP1279, MP1281, MP1284, MP1285). Aparecen con sucesos relacionados:
  un parto, un celo, una mastitis, el saneamiento… Cada una trae una explicación.
- **Banco**: préstamos de 20.000, 50.000 o 100.000 € (4,5 %) con cuota semanal; el banco presta
  hasta la mitad del patrimonio. Con la caja en negativo se pagan intereses y, por debajo de
  -30.000 €, llega la bancarrota (fin de la partida).
- **Inversiones**: robot de ordeño, carro mezclador y placas solares.
- **Trabajo**: tú y tu familia aportáis 72 h por semana. Más vacas son más horas; con exceso de
  trabajo se ven menos celos y hay más mastitis. Se puede contratar a media jornada o a jornada
  completa.
- **PAC**: pago básico por hectárea cada diciembre, con ecorrégimen si hay pastoreo.
- `uv run gandeiro --libre` empieza en modo libre, sin campaña ni preguntas.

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
