"""
Extrae, de forma determinista, las secciones de cada programa electoral por tema.

Entrada : programs/texto/<PARTIDO>.txt  (texto completo del PDF, extraído con pdftotext,
          con marcas "===== PÁGINA N =====")
Salida  : programs/extractos/<PARTIDO>_<tema>.txt  y  programs/extractos/resumen.csv

Cada sección se corta entre un marcador de INICIO y uno de FIN (títulos del propio
programa o marcas de página). Se buscan solo a partir de la página `desde` para
saltarse el índice. Si un marcador no se encuentra, el script falla (mejor que cortar mal).
"""
import csv
import re
from pathlib import Path

BASE = Path(__file__).parent
TEXTO = BASE / "texto"
SALIDA = BASE / "extractos"

# (inicio, fin) -> texto literal del programa; los espacios/saltos de línea se toleran.
SECCIONES = {
    "PP": {
        "desde": 8,
        "vivienda": [("4.1 SE CONSTRUIRÁ UN MILLÓN DE VIVIENDAS", "4.2 ESPAÑA SERÁ EL MEJOR PAÍS")],
        "educacion": [("4.7 ESPAÑA TENDRÁ SU MEJOR RESULTADO EN PISA", "4.8 SEREMOS REFERENTE MUNDIAL")],
        "sanidad": [("4.8 SEREMOS REFERENTE MUNDIAL", "4.9 ESPAÑA PUEDE SER POTENCIA")],
        "inmigracion": [
            ("1.5 NUESTRO PAÍS RECUPERARÁ EL CONTROL", "1.7 EL GOBIERNO LLEGARÁ EL PRIMERO"),
            ("3.5 LA NACIONALIDAD ES UN VÍNCULO", "===== PÁGINA 41 ====="),
        ],
    },
    "PSOE": {
        "desde": 5,
        "vivienda": [("Una política ambiciosa para garantizar el derecho a la vivienda",
                      "===== PÁGINA 34 =====")],
        "sanidad": [("La sanidad pública, la gran prioridad", "La educación pública: motor de progreso")],
        "educacion": [("La educación pública: motor de progreso", "Deporte, fuente de bienestar")],
        "inmigracion": [("Impulsar una política migratoria regular, humana y eficaz",
                         "Una tecnología al servicio de la gente")],
    },
    "FrenteAmplio": {
        "desde": 7,
        "vivienda": [("1.1. Un gran parque público y asequible", "===== PÁGINA 20 =====")],
        "sanidad": [("2.4. Una sanidad pública más fuerte", "2.5. Una educación pública para la igualdad")],
        "educacion": [("2.5. Una educación pública para la igualdad", "===== PÁGINA 34 =====")],
        "inmigracion": [("16.1. Ley Integral Antirracismo", "===== PÁGINA 129 =====")],
    },
    "VOX": {
        "desde": 6,
        "vivienda": [("===== PÁGINA 23 =====", "===== PÁGINA 27 =====")],
        "sanidad": [("===== PÁGINA 37 =====", "===== PÁGINA 41 =====")],
        "educacion": [("===== PÁGINA 41 =====", "76. Promoción de la cultura nacional")],
        "inmigracion": [("===== PÁGINA 15 =====", "===== PÁGINA 23 =====")],  # Inmigración + Prioridad nacional
    },
}


def patron(literal: str) -> re.Pattern:
    """Convierte un texto literal en regex que tolera espacios y saltos de línea."""
    partes = [re.escape(p) for p in literal.split()]
    return re.compile(r"\s+".join(partes), flags=re.IGNORECASE)


# Líneas que no son contenido: cabeceras/pies de página repetidos en cada página.
CABECERAS = {
    "PROGRAMA ELECTORAL FRENTE AMPLIO",
    "ACABAR CON LA ESPECULACIÓN Y GARANTIZAR EL DERECHO A LA VIVIENDA",
    "DERECHOS SOCIALES PARA UNA VIDA DIGNA",
    "MIGRACIONES Y ANTIRRACISMO",
    "ES SENTIDO COMÚN",
}
# Texto de relleno del PP en huecos de medidas aún no anunciadas.
RELLENO_PP = re.compile(
    r"Permanezca\s+atento\s+a\s+la\s+campaña\s+para\s+conocer\s+esta\s+nueva\s+medida",
    flags=re.IGNORECASE)
MARCA = re.compile(r"(===== PÁGINA (\d+) =====\n)")


def limpiar(texto: str, partido: str) -> str:
    """Quita solo ruido de maquetación; nunca contenido del programa."""
    texto = RELLENO_PP.sub("", texto)
    trozos = MARCA.split(texto)  # [antes, marca, num, bloque, marca, num, bloque, ...]
    salida = []
    for i in range(1, len(trozos), 3):
        marca, num, bloque = trozos[i], trozos[i + 1], trozos[i + 2]
        lineas = [l.rstrip() for l in bloque.splitlines()]
        lineas = [l for l in lineas if l.strip() not in CABECERAS]
        lineas = [l for l in lineas if l.strip() not in {"●", "•", "▶", "▪", "■"}]
        if partido == "PP":
            # En el PP los números sueltos son el nº de medida: solo se quita el nº de página.
            no_vacias = [k for k, l in enumerate(lineas) if l.strip()]
            extremos = {no_vacias[0], no_vacias[-1]} if no_vacias else set()
            lineas = [l for k, l in enumerate(lineas)
                      if not (k in extremos and l.strip() == num)]
        else:
            # En el resto, una línea con solo un número es siempre número de página.
            lineas = [l for l in lineas if not re.fullmatch(r"\s*\d{1,3}\s*", l)]
        bloque = "\n".join(lineas)
        # Palabras partidas con guion a final de línea: "CALCU-\n\nLANDO" -> "CALCULANDO"
        bloque = re.sub(r"(\w)-\n\s*(\w)", r"\1\2", bloque)
        bloque = re.sub(r"\n{3,}", "\n\n", bloque).strip()
        if bloque:  # páginas vacías fuera
            salida.append(marca + bloque)
    texto = "\n\n".join(salida)
    # Palabra partida entre dos páginas: se completa antes de la marca de página.
    texto = re.sub(r"(\w)-\n\n(===== PÁGINA \d+ =====\n)(\w+)\s?", r"\1\3\n\n\2", texto)
    return texto.strip() + "\n"


def paginas_de(texto: str) -> str:
    nums = [int(n) for n in re.findall(r"===== PÁGINA (\d+) =====", texto)]
    return f"{min(nums)}-{max(nums)}" if nums else ""


def main():
    SALIDA.mkdir(exist_ok=True)
    filas = []
    for partido, conf in SECCIONES.items():
        completo = (TEXTO / f"{partido}.txt").read_text(encoding="utf-8")
        m_desde = re.search(rf"===== PÁGINA {conf['desde']} =====", completo)
        offset = m_desde.start()
        for tema, cortes in conf.items():
            if tema == "desde":
                continue
            trozos = []
            for ini, fin in cortes:
                m_ini = patron(ini).search(completo, offset)
                if not m_ini:
                    raise ValueError(f"{partido}/{tema}: no encuentro el inicio {ini!r}")
                m_fin = patron(fin).search(completo, m_ini.end())
                if not m_fin:
                    raise ValueError(f"{partido}/{tema}: no encuentro el fin {fin!r}")
                # página en la que empieza el trozo (por si el inicio no es una marca de página)
                previas = re.findall(r"===== PÁGINA (\d+) =====", completo[:m_ini.start()])
                cabecera = "" if ini.startswith("=====") else f"===== PÁGINA {previas[-1]} =====\n"
                trozos.append(cabecera + completo[m_ini.start():m_fin.start()])
            texto = limpiar("\n\n".join(trozos), partido)
            ruta = SALIDA / f"{partido}_{tema}.txt"
            ruta.write_text(texto, encoding="utf-8")
            sin_marcas = re.sub(r"===== PÁGINA \d+ =====", "", texto)
            filas.append({
                "partido": partido, "tema": tema, "fichero": ruta.name,
                "paginas_pdf": paginas_de(texto), "palabras": len(sin_marcas.split()),
                "caracteres": len(sin_marcas),
            })
            print(f"{partido:13s} {tema:12s} págs {paginas_de(texto):8s} {filas[-1]['palabras']:6d} palabras")

    with open(SALIDA / "resumen.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)


if __name__ == "__main__":
    main()
