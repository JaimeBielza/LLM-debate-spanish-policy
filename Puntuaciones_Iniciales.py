"""
Puntuaciones iniciales ("pre"): cada agente valora sus medidas y las del rival
antes de cualquier debate. Se repite N veces: esa dispersión es el control del
ruido (cuánto varía la nota solo por volver a preguntar).

Uso:
    python Puntuaciones_Iniciales.py
    python Puntuaciones_Iniciales.py --pareja VOX-FrenteAmplio --tema sanidad
"""
import argparse

from prompts.agents import AGENTE
from utils import *

N_REPETICIONES = 8   # reducido de 20 por presupuesto
TEMAS = ["vivienda", "educacion", "inmigracion", "sanidad"]
PAREJAS = [("PP", "PSOE"), ("VOX", "FrenteAmplio")]
NOMBRES = ("user1", "user2")


def primeras_puntuaciones(pregunta: str, agente: dict) -> str:
    messages = [
        {"role": "system", "content": agente["system_prompt"]},
        {"role": "user", "content": pregunta},
    ]
    return call_LLM(messages)


def ejecutar(pareja: tuple[str, str], tema: str):
    a, b = pareja
    programas = {p: load_programa(p, tema) for p in pareja}
    agentes = {
        p: crear_agente(AGENTE, p, tema, programas[p], load_descripciones(p), nombre)
        for p, nombre in zip(pareja, NOMBRES)
    }
    rival = {a: b, b: a}

    for i in range(N_REPETICIONES):
        print(f"{a} vs {b} · {tema} · vez {i + 1}/{N_REPETICIONES}")
        for p in pareja:
            pregunta = pregunta_puntuacion(programas[rival[p]], tema, momento="pre")
            respuesta = primeras_puntuaciones(pregunta, agentes[p])
            registro = formatear_respuesta(respuesta, p, rival[p], tema, "pre", i + 1, MODEL)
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
