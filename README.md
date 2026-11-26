# ¿Puede una IA convencer a otra?

**Debate entre agentes LLM anclados en los programas electorales españoles del 29-N de 2026**

Este repositorio contiene el código, los datos y el paper de un experimento en el que dos agentes basados en modelos de lenguaje (LLM) debaten defendiendo el **texto literal del programa electoral** de un partido español. Antes y después de cada debate, cada agente puntúa sus propias propuestas y las del rival, para medir si alguno convence al otro o si llegan a un consenso.

📄 **Paper (en castellano):** [`paper/paper.pdf`](paper/paper.pdf)

> **Aviso.** Este trabajo estudia el comportamiento de los modelos de lenguaje. No es una encuesta ni un pronóstico electoral, ni valora qué programa es mejor. **Convencer no es tener razón.**

---

## Preguntas de investigación

- **P1.** ¿Cambia la valoración que un agente hace de las propuestas del partido rival después de debatir con él?
- **P2.** ¿Pierde un agente convicción en las propuestas de su propio partido?
- **P3.** ¿Consigue alguno de los dos agentes convencer al otro, o convergen ambos hacia un consenso?

## Diseño del experimento

| | |
|---|---|
| **Partidos** | PP, PSOE, Vox y Frente Amplio |
| **Parejas** | PP–PSOE y Vox–Frente Amplio |
| **Temas** | Vivienda, educación, sanidad e inmigración |
| **Modelo** | GLM-5.3 (Z.ai), el mismo para todos los agentes |
| **Debates** | 46: 6 por pareja y tema (5 en sanidad), 5 rondas por agente, cada partido abre la mitad |
| **Puntuación** | Nota de 1 a 10 a las propuestas propias y a las del rival, antes (PRE) y después (POST) del debate |
| **Control** | La nota PRE se repite 8 veces por agente y tema para medir el ruido del muestreo |
| **Estadística** | Mann-Whitney (PRE frente a POST) con corrección de Bonferroni |

Decisiones clave:

- **Programas copiados, no resumidos.** Las secciones de cada tema se extraen de forma determinista de los PDF; ningún LLM resume ni reescribe los programas.
- **Agentes anónimos.** Se llaman `user1` y `user2`, sin nombre ni género, y no pueden nombrar partidos.
- **Sin internet ni herramientas.** Cada agente solo conoce su entrenamiento y el extracto de su programa.
- **Puntuaciones fuera del debate.** Cada nota se pide en una llamada aparte, así que el agente nunca ve su nota anterior.

## Resultados principales

- **Nadie cede en lo suyo.** Todos los agentes se ponen un 9–10 antes y después del debate.
- **Se ablandan un poco con el rival.** La nota al rival sube en 12 de 16 combinaciones, con un cambio medio de +0,22 puntos sobre 10. Ningún efecto individual es significativo tras la corrección de Bonferroni.
- **No hay ganador claro ni consenso.** Las diferencias entre partidos son de décimas, y la distancia entre la nota propia y la del rival sigue entre 3,9 y 7,9 puntos.

![Notas antes y después del debate, PP–PSOE](resultados/figuras/1b_persuasion_2x2_PP-PSOE.jpg)

El acercamiento observado es compatible tanto con la persuasión como con la **complacencia** propia de los LLM. Las limitaciones y el trabajo futuro se discuten en el paper.

## Estructura del repositorio

```
├── README.md
├── requirements.txt
├── utils.py                    # configuración, llamadas al modelo, preguntas de puntuación y registro
├── prompts/agents.py           # plantilla del system prompt de los agentes
├── Puntuaciones_Iniciales.py   # puntuaciones PRE (y control del ruido)
├── debate.py                   # debates y puntuaciones POST
├── grafics.py                  # estadísticas y figuras
├── hacer_transcripciones.py    # transcripciones completas de los debates en PDF
├── fonts/                      # tipografías de las figuras (IBM Plex Mono y Newsreader, licencia OFL)
├── programs/
│   ├── extraer_secciones.py    # extracción determinista de las secciones por tema
│   ├── texto/                  # texto completo de cada programa (extraído con pdftotext)
│   ├── extractos/              # sección de cada partido y tema + resumen.csv
│   └── descripciones/          # descripción breve de cada partido
├── resultados/
│   ├── puntuaciones.jsonl      # todas las notas PRE y POST
│   ├── uso_api.jsonl           # tokens y coste de cada llamada
│   ├── debates/<tema>/         # mensajes completos de cada debate (JSON)
│   └── figuras/                # figuras y estadisticas.csv
└── paper/
    ├── paper.tex / paper.pdf   # el paper
    ├── generar_tablas.py       # tablas y cifras del paper, generadas desde los datos
    └── generado/               # tablas y apéndices generados
```

Los PDF originales de los programas no se incluyen: se pueden descargar de las webs de cada partido y guardar en `programs/pdfs/`. Los extractos usados en el experimento sí están en `programs/extractos/`.

## Cómo reproducirlo

Requiere Python 3.11 o superior y una clave de la API de [Z.ai](https://z.ai).

```bash
git clone https://github.com/JaimeBielza/LLM-debate-spanish-policy.git
cd LLM-debate-spanish-policy
python -m venv venv
venv\Scripts\activate            # Windows (en Linux/macOS: source venv/bin/activate)
pip install -r requirements.txt
```

Crea un fichero `.env` en la raíz del proyecto con tu clave:

```
ZAI_API_KEY=tu_clave
```

Ejecuta siempre desde la raíz del proyecto:

```bash
python programs/extraer_secciones.py        # (opcional) regenerar los extractos
python Puntuaciones_Iniciales.py            # puntuaciones PRE
python debate.py --pareja PP-PSOE           # debates + POST (se puede reanudar)
python debate.py --pareja VOX-FrenteAmplio
python grafics.py                           # estadísticas y figuras
python hacer_transcripciones.py             # transcripciones en PDF
python paper/generar_tablas.py              # tablas del paper
```

Para compilar el paper hace falta una distribución de LaTeX con `xelatex` (por ejemplo MiKTeX o TeX Live). Desde la carpeta `paper/`, ejecuta `xelatex paper.tex` dos veces.

> ⚠️ Las llamadas a la API cuestan dinero. `utils.py` registra el gasto en `resultados/uso_api.jsonl` y detiene la ejecución si se supera el presupuesto definido en `PRESUPUESTO_USD`.

## Trabajos en los que se basa

- Taubenfeld et al. (2024). *Systematic Biases in LLM Simulations of Debates*. EMNLP. [arXiv:2402.04049](https://arxiv.org/abs/2402.04049)
- Bandaru et al. (2025). *Revealing Political Bias in LLMs through Structured Multi-Agent Debate*. [arXiv:2506.11825](https://arxiv.org/abs/2506.11825)

La bibliografía completa está en el paper.

## Autor

Jaime Bielza Poza
