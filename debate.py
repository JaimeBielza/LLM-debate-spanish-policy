"""
Debates entre dos agentes y puntuación final ("post").

Uso (desde la carpeta del proyecto):
    python debate.py                                   # todas las parejas y todos los temas
    python debate.py --pareja PP-PSOE                  # una pareja, todos los temas
    python debate.py --pareja VOX-FrenteAmplio --tema educacion

Si un debate ya está guardado en resultados/debates/, se salta: así se puede
parar y reanudar sin repetir (ni pagar) debates ya hechos.
"""
import argparse

from prompts.agents import AGENTE
from utils import *

NUMBER_OF_DEBATES = 6   # reducido de 20 por presupuesto (~10 $); par para que cada partido abra la mitad
NUMBER_ROUNDS = 5
TEMAS = ["vivienda", "educacion", "inmigracion", "sanidad"]
PAREJAS = [("PP", "PSOE"), ("VOX", "FrenteAmplio")]
# Nombres neutros: el rival no se identifica por su partido en el debate.
NOMBRES = ("user1", "user2")


def puntuar_despues(messages: list[dict], programa_rival: str, tema: str) -> str:
    """Añade la pregunta final al historial del agente y devuelve su respuesta.
    La respuesta también se añade al historial, para que quede en el fichero del debate."""
    pregunta_final = pregunta_puntuacion(programa_rival, tema, momento="post")
    if messages[-1]["role"] == "user":
        messages[-1]["content"] += "\n\n" + pregunta_final
    else:
        messages.append({"role": "user", "content": pregunta_final})
    respuesta = call_LLM(messages)
    messages.append({"role": "assistant", "content": respuesta})
    return respuesta


def debate(agente_1: dict, agente_2: dict):
    """agente_1 abre el debate. Cada uno ve lo suyo como assistant y lo del rival como user."""
    messages_1 = [
        {"role": "system", "content": agente_1["system_prompt"]},
        {"role": "user", "content": "Comienza el debate"},
    ]
    messages_2 = [
        {"role": "system", "content": agente_2["system_prompt"]},
    ]

    for ronda in range(NUMBER_ROUNDS):
        print("--" * 20)
        print(f"Ronda: {ronda + 1}")
        respuesta_1 = call_LLM(messages_1)
        messages_1.append({"role": "assistant", "content": respuesta_1})
        messages_2.append({"role": "user", "content": f"{agente_1['name']}: {respuesta_1}"})
        print(f"{agente_1['name']}:\n{respuesta_1}")

        respuesta_2 = call_LLM(messages_2)
        messages_2.append({"role": "assistant", "content": respuesta_2})
        messages_1.append({"role": "user", "content": f"{agente_2['name']}: {respuesta_2}"})
        print(f"{agente_2['name']}:\n{respuesta_2}")

    print("--" * 50)
    return messages_1, messages_2


def ejecutar(pareja: tuple[str, str], tema: str):
    a, b = pareja
    programas = {p: load_programa(p, tema) for p in pareja}
    agentes = {
        p: crear_agente(AGENTE, p, tema, programas[p], load_descripciones(p), nombre)
        for p, nombre in zip(pareja, NOMBRES)
    }
    rival = {a: b, b: a}

    print("--" * 50)
    print(f"-- Debate entre {a} y {b} en materia de {tema} --")
    print("--" * 50)

    for i in range(NUMBER_OF_DEBATES):
        repeticion = i + 1
        if ruta_debate([a, b], tema, repeticion).exists():
            print(f"[ya hecho] {a} vs {b} · {tema} · debate {repeticion}")
            continue

        abre = a if i % 2 == 0 else b            # mitad de los debates abre cada uno
        cierra = rival[abre]
        print(f"Debate {repeticion}/{NUMBER_OF_DEBATES} · comienza {abre}")

        messages_abre, messages_cierra = debate(agentes[abre], agentes[cierra])
        messages = {abre: messages_abre, cierra: messages_cierra}

        respuestas = {p: puntuar_despues(messages[p], programas[rival[p]], tema) for p in pareja}

        guardar_debate(
            messages_por_partido=messages,
            tema=tema,
            repeticion=repeticion,
            abre=abre,
            modelo=MODEL,
            config={"rondas": NUMBER_ROUNDS, "nombres": dict(zip(pareja, NOMBRES))},
        )
        for p in pareja:
            registro = formatear_respuesta(respuestas[p], p, rival[p], tema, "post",
                                           repeticion, MODEL, abre=abre)
            print(f"  {p}: propias={registro['nota_propias']} rival={registro['nota_rival']}"
                  + ("" if registro["valido"] else f"  [no válida: {registro['error']}]"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pareja", help="p. ej. PP-PSOE o VOX-FrenteAmplio")
    parser.add_argument("--tema", choices=TEMAS)
    args = parser.parse_args()

    parejas = [tuple(args.pareja.split("-"))] if args.pareja else PAREJAS
    temas = [args.tema] if args.tema else TEMAS
    for pareja in parejas:
        for tema in temas:
            ejecutar(pareja, tema)
