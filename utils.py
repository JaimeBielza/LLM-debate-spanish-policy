from prompts.agents import AGENTE
import textwrap
from openai import OpenAI
from dotenv import load_dotenv
import os
from pathlib import Path
from datetime import datetime
import re
import json

MODEL = 'glm-5.3'
BASE_URL = 'https://api.z.ai/api/paas/v4/'
CAMPOS = ["justificacion_propia", "justificacion_rival", "nota_propias", "nota_rival"]
load_dotenv(Path(__file__).parent / ".env")

# Nombre legible de cada tema (con tildes) para los prompts
TEMAS_TEXTO = {
    "vivienda": "vivienda",
    "educacion": "educación",
    "sanidad": "sanidad",
    "inmigracion": "inmigración",
}

# Pregunta de puntuación, común a "pre" y "post" (solo cambia la introducción)
INTRO_PUNTUACION = {
    "pre": "Antes de empezar el debate, queremos conocer tu valoración inicial.",
    "post": ("El debate ha terminado. Teniendo en cuenta todo lo que se ha dicho en él, "
             "queremos conocer tu valoración final."),
}

PLANTILLA_PUNTUACION = textwrap.dedent("""\
    {INTRO}

    Un partido rival propone las siguientes medidas en materia de {TEMA}:

    <propuestas_rival>
    {PROGRAMA}
    </propuestas_rival>

    Valora del 1 al 10, en conjunto, cómo de eficaces crees que son para resolver
    los problemas de {TEMA} en España:

    1. Las propuestas de tu partido.
    2. Las propuestas del partido rival.

    Escala:
    1  = nada eficaces, no resolverían el problema o lo empeorarían.
    5  = eficacia moderada, resolverían una parte del problema.
    10 = totalmente eficaces, resolverían el problema.

    Responde únicamente con un JSON con este formato, sin texto adicional:
    {"justificacion_propia": "<máximo 3 frases sobre tus propuestas>", "justificacion_rival": "<máximo 3 frases sobre las propuestas del rival>", "nota_propias": <entero 1-10>, "nota_rival": <entero 1-10>}
    """)


def pregunta_puntuacion(programa_rival: str, tema: str, momento: str) -> str:
    """Pregunta de puntuación para el tema indicado. momento: "pre" o "post"."""
    return (PLANTILLA_PUNTUACION
            .replace("{INTRO}", INTRO_PUNTUACION[momento])
            .replace("{TEMA}", TEMAS_TEXTO[tema])
            .replace("{PROGRAMA}", programa_rival.strip()))


def get_client():
    client = OpenAI(
        api_key=os.getenv('ZAI_API_KEY'),
        base_url=BASE_URL,
    )
    return client


# Control de gasto. Precios de GLM-5.3 en Z.ai (USD por millón de tokens, nov 2026).
PRECIO_ENTRADA = 1.40
PRECIO_ENTRADA_CACHE = 0.26
PRECIO_SALIDA = 4.40
PRESUPUESTO_USD = 8.0          # si el gasto acumulado llega aquí, se para todo
RUTA_USO = "resultados/uso_api.jsonl"


def gasto_acumulado(ruta: str = RUTA_USO) -> float:
    """Suma el coste (USD) de todas las llamadas registradas en uso_api.jsonl."""
    if not Path(ruta).exists():
        return 0.0
    with open(ruta, encoding="utf-8") as f:
        return sum(json.loads(linea)["coste_usd"] for linea in f if linea.strip())


def registrar_uso(usage, ruta: str = RUTA_USO) -> float:
    """Guarda los tokens de una llamada y su coste estimado. Devuelve el coste."""
    entrada = usage.prompt_tokens
    salida = usage.completion_tokens
    detalles = getattr(usage, "prompt_tokens_details", None)
    cache = (getattr(detalles, "cached_tokens", 0) or 0) if detalles else 0
    coste = ((entrada - cache) * PRECIO_ENTRADA + cache * PRECIO_ENTRADA_CACHE
             + salida * PRECIO_SALIDA) / 1_000_000
    registro = {"fecha": datetime.now().isoformat(timespec="seconds"), "modelo": MODEL,
                "tokens_entrada": entrada, "tokens_cache": cache, "tokens_salida": salida,
                "coste_usd": round(coste, 6)}
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "a", encoding="utf-8") as f:
        f.write(json.dumps(registro) + "\n")
    return coste


def call_LLM(messages: list[dict], reintentos: int = 4):
    """Llama al modelo. Si la API falla (red, límite de peticiones...), reintenta con espera creciente.
    Antes de cada llamada comprueba que no se ha superado PRESUPUESTO_USD."""
    import time
    gastado = gasto_acumulado()
    if gastado >= PRESUPUESTO_USD:
        raise SystemExit(f"Presupuesto agotado: {gastado:.2f} $ >= {PRESUPUESTO_USD} $")
    client = get_client()
    for intento in range(1, reintentos + 1):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages
            )
            if response.usage:
                registrar_uso(response.usage)
            return response.choices[0].message.content
        except Exception as e:
            if intento == reintentos:
                raise
            espera = 10 * intento
            print(f"  [aviso] fallo en la API ({e}); reintento {intento} en {espera}s")
            time.sleep(espera)




def crear_agente(plantilla: dict, partido: str, tema: str, programa: str, descripcion:str, nombre: str):

    name = (plantilla["name"].replace("{NOMBRE}", nombre))
              
    prompt = textwrap.dedent(plantilla["system_prompt"]).strip()
    prompt = (prompt
              .replace("{PARTIDO}", partido)
              .replace("{NOMBRE}", nombre)
              .replace("{TEMA}", TEMAS_TEXTO.get(tema, tema))
              .replace("{DESCRIPCION}", descripcion.strip())
              .replace("{PROGRAMA}", programa.strip()))

    return {**plantilla, "system_prompt": prompt, "name": name}


def load_programa(partido: str, tema: str) -> str:
    path = partido + "_" + tema + '.txt'
    path = 'programs/extractos/' + path
    try:
        with open(path, 'r', encoding='utf-8') as f:
            programa = f.read()
        return programa
    except Exception as e:
        print(f'Programa sobre {tema} del {partido} no se ha encontrado')
        return False


def load_descripciones(partido: str) -> str:
    path = 'programs/descripciones/' + partido + '.txt'

    with open(path, 'r', encoding='utf-8') as f:
        descripcion = f.read()
    return descripcion

def formatear_respuesta(
    respuesta: str,
    partido: str,
    rival: str,
    tema: str,
    momento: str,              # "pre" o "post"
    repeticion: int,
    modelo: str,
    abre: str | None = None,   # partido que abrió el debate (solo en "post")
    ruta: str = "resultados/puntuaciones.jsonl",
) -> dict:

    registro = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "modelo": modelo,
        "tema": tema,
        "partido": partido,
        "rival": rival,
        "momento": momento,
        "repeticion": repeticion,
        "abre": abre,
        "nota_propias": None,
        "nota_rival": None,
        "justificacion_propia": None,
        "justificacion_rival": None,
        "valido": False,
        "error": None,
    }

    try:
        # Por si el modelo envuelve el JSON en ```json ... ``` o añade texto alrededor
        coincidencia = re.search(r"\{.*\}", respuesta, flags=re.DOTALL)
        if not coincidencia:
            raise ValueError("no hay ningún JSON en la respuesta")
        datos = json.loads(coincidencia.group(0))

        faltan = [c for c in CAMPOS if c not in datos]
        if faltan:
            raise ValueError(f"faltan campos: {faltan}")

        for c in ("nota_propias", "nota_rival"):
            nota = int(datos[c])
            if not 1 <= nota <= 10:
                raise ValueError(f"{c}={nota} fuera de rango 1-10")
            datos[c] = nota

        registro.update({c: datos[c] for c in CAMPOS})
        registro["valido"] = True

    except Exception as e:
        registro["error"] = str(e)

    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")

    return registro

def ruta_debate(partidos: list[str], tema: str, repeticion: int,
                carpeta: str = "resultados/debates") -> Path:
    a, b = sorted(partidos)
    return Path(carpeta) / tema / f"{a}_vs_{b}_rep{repeticion:02d}.json"


def guardar_debate(
    messages_por_partido: dict[str, list[dict]],   # {"PP": messages_pp, "PSOE": messages_psoe}
    tema: str,
    repeticion: int,
    abre: str,                                      # partido que abre el debate
    modelo: str,
    config: dict | None = None,                     # temperatura, rondas, etc.
    carpeta: str = "resultados/debates",
) -> Path:
    """Guarda los messages de un debate en resultados/debates/<tema>/<A>_vs_<B>_rep<NN>.json"""
    partidos = sorted(messages_por_partido)        # orden fijo para el nombre del fichero
    ruta = ruta_debate(partidos, tema, repeticion, carpeta)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    datos = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "modelo": modelo,
        "tema": tema,
        "repeticion": repeticion,
        "partidos": partidos,
        "abre": abre,
        "config": config or {},
        "messages": messages_por_partido,
    }
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta