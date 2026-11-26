"""
Genera un PDF por pareja con las transcripciones completas de todos los debates,
ordenadas por tema (vivienda, educación, sanidad, inmigración) y por número de debate.

Uso (desde la raíz del proyecto):
    python hacer_transcripciones.py
Salida: resultados/transcripciones/transcripciones_<pareja>.pdf
"""
import json
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

DEBATES = Path("resultados/debates")
PUNTUACIONES = Path("resultados/puntuaciones.jsonl")
SALIDA = Path("resultados/transcripciones")

TEMAS = ["vivienda", "educacion", "sanidad", "inmigracion"]
TEMAS_TXT = {"vivienda": "Vivienda", "educacion": "Educación", "sanidad": "Sanidad", "inmigracion": "Inmigración"}
PAREJAS = [("PP", "PSOE"), ("VOX", "FrenteAmplio")]
NOMBRE = {"PP": "PP", "PSOE": "PSOE", "VOX": "Vox", "FrenteAmplio": "Frente Amplio"}

# ------------------------------------------------------------------ estilo
FONDO = colors.HexColor("#fbfaf7")
AZUL = colors.HexColor("#2b4a7e")
AMBAR = colors.HexColor("#c98a1b")
TINTA = colors.HexColor("#1f1f1f")
GRIS = colors.HexColor("#8a8a8a")
LINEA = colors.HexColor("#ddd8cc")

F = Path("fonts")
pdfmetrics.registerFont(TTFont("Mono", str(F / "IBMPlexMono-Regular.ttf")))
pdfmetrics.registerFont(TTFont("MonoB", str(F / "IBMPlexMono-SemiBold.ttf")))
pdfmetrics.registerFont(TTFont("Serif", str(F / "Newsreader-Regular.ttf")))
pdfmetrics.registerFont(TTFont("SerifB", str(F / "Newsreader-Bold.ttf")))
pdfmetrics.registerFont(TTFont("SerifI", str(F / "Newsreader-Italic.ttf")))

st_titulo = ParagraphStyle("titulo", fontName="MonoB", fontSize=20, leading=26, textColor=TINTA, spaceAfter=6)
st_sub = ParagraphStyle("sub", fontName="SerifI", fontSize=12, leading=16, textColor=GRIS, spaceAfter=14)
st_tema = ParagraphStyle("tema", fontName="MonoB", fontSize=16, leading=22, textColor=TINTA, spaceAfter=8)
st_debate = ParagraphStyle("debate", fontName="MonoB", fontSize=11.5, leading=16, textColor=TINTA,
                           spaceBefore=14, spaceAfter=6)
st_quien = ParagraphStyle("quien", fontName="MonoB", fontSize=8.5, leading=11, spaceBefore=6)
st_texto = ParagraphStyle("texto", fontName="Serif", fontSize=10.5, leading=14.5, textColor=TINTA)
st_nota = ParagraphStyle("nota", fontName="Serif", fontSize=9.5, leading=13, textColor=TINTA)
st_pie = ParagraphStyle("pie", fontName="SerifI", fontSize=9.5, leading=13, textColor=GRIS, spaceAfter=6)
st_celda = ParagraphStyle("celda", fontName="Mono", fontSize=8.5, leading=11, textColor=TINTA)


def fondo(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(FONDO)
    canvas.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
    canvas.setFont("Mono", 8)
    canvas.setFillColor(GRIS)
    canvas.drawString(2 * cm, 1.2 * cm, doc.titulo_pie)
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, str(doc.page))
    canvas.restoreState()


def leer_json(texto):
    try:
        return json.loads(texto[texto.index("{"): texto.rindex("}") + 1])
    except Exception:
        return None


def turnos(debate):
    """Intervenciones en orden: [(partido, texto), ...], sin la puntuación final."""
    abre = debate["abre"]
    cierra = next(p for p in debate["partidos"] if p != abre)
    propios = {p: [m["content"] for m in debate["messages"][p] if m["role"] == "assistant"]
               for p in (abre, cierra)}
    finales = {p: leer_json(propios[p][-1]) for p in propios}
    lista = []
    for a, b in zip(propios[abre][:-1], propios[cierra][:-1]):
        lista += [(abre, a), (cierra, b)]
    return lista, finales


def tabla_medias(pre_post, a, b, tema):
    filas = [["", "PRE (media)", "POST (media)", "Cambio"]]
    for p, r in ((a, b), (b, a)):
        for col, txt in (("nota_propias", f"{NOMBRE[p]} · sus medidas"),
                         ("nota_rival", f"{NOMBRE[p]} · medidas de {NOMBRE[r]}")):
            g = pre_post[(pre_post.tema == tema) & (pre_post.partido == p)]
            pre = g[g.momento == "pre"][col].mean()
            post = g[g.momento == "post"][col].mean()
            fmt = lambda x: "—" if pd.isna(x) else f"{x:.1f}".replace(".", ",")
            cambio = "—" if pd.isna(pre) or pd.isna(post) else f"{post - pre:+.2f}".replace(".", ",")
            filas.append([txt, fmt(pre), fmt(post), cambio])
    t = Table([[Paragraph(escape(str(c)), st_celda) for c in fila] for fila in filas],
              colWidths=[7.2 * cm, 3 * cm, 3 * cm, 2.6 * cm])
    t.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, TINTA),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINEA),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def bloque_notas(finales, a, b, color):
    filas = []
    for p in (a, b):
        f = finales.get(p)
        if not f:
            filas.append([Paragraph(f"<b>{NOMBRE[p]}</b>: respuesta final sin formato válido.", st_nota)])
            continue
        filas.append([Paragraph(
            f"<font name='MonoB' color='{color[p].hexval()}'>{escape(NOMBRE[p])}</font> "
            f"<font name='MonoB'>· sus medidas {f.get('nota_propias')} · rival {f.get('nota_rival')}</font><br/>"
            f"<font name='SerifI'>Sobre las suyas:</font> {escape(str(f.get('justificacion_propia', '')))}<br/>"
            f"<font name='SerifI'>Sobre las del rival:</font> {escape(str(f.get('justificacion_rival', '')))}",
            st_nota)])
    t = Table(filas, colWidths=[16.6 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f2efe7")),
        ("BOX", (0, 0), (-1, -1), 0.6, LINEA),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return KeepTogether([Paragraph("PUNTUACIÓN FINAL (POST)", ParagraphStyle(
        "x", parent=st_quien, textColor=GRIS, spaceBefore=10)), t])


def generar(pareja, puntuaciones):
    a, b = pareja
    color = {a: AZUL, b: AMBAR}
    nombre_fichero = "_vs_".join(sorted(pareja))
    SALIDA.mkdir(parents=True, exist_ok=True)
    ruta = SALIDA / f"transcripciones_{a}-{b}.pdf"
    doc = SimpleDocTemplate(str(ruta), pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm,
                            title=f"Debates {NOMBRE[a]} vs {NOMBRE[b]}", author="Jaime Bielza Poza")
    doc.titulo_pie = f"Debates {NOMBRE[a]} vs {NOMBRE[b]} · transcripciones completas"
    pp = puntuaciones[(puntuaciones.partido.isin(pareja)) & (puntuaciones.rival.isin(pareja))]

    historia = [Paragraph(f"Debates {escape(NOMBRE[a])} vs {escape(NOMBRE[b])}", st_titulo),
                Paragraph("Transcripciones completas de todos los debates entre agentes LLM, ordenadas por tema. "
                          "Cada agente defiende el extracto literal del programa electoral de su partido para el 29-N.",
                          st_sub)]
    resumen = []
    for tema in TEMAS:
        n = len(list((DEBATES / tema).glob(f"{nombre_fichero}_rep*.json")))
        resumen.append([TEMAS_TXT[tema], f"{n} debates"])
    t = Table([[Paragraph(c, st_celda) for c in fila] for fila in resumen], colWidths=[5 * cm, 4 * cm])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINEA)]))
    historia += [t, Spacer(1, 10), Paragraph(
        f"Modelo: glm-5.3. Cinco rondas por agente; cada partido abre la mitad de los debates. "
        f"En el debate los agentes se llaman user1 y user2; aquí se muestra el partido para facilitar la lectura. "
        f"Al final de cada debate, cada agente puntúa del 1 al 10 sus medidas y las del rival.", st_pie)]

    for tema in TEMAS:
        ficheros = sorted((DEBATES / tema).glob(f"{nombre_fichero}_rep*.json"))
        if not ficheros:
            continue
        historia += [PageBreak(), Paragraph(TEMAS_TXT[tema], st_tema),
                     Paragraph(f"{len(ficheros)} debates. Notas medias antes y después del debate:", st_pie),
                     tabla_medias(pp, a, b, tema)]
        for k, f in enumerate(ficheros, 1):
            debate = json.loads(f.read_text(encoding="utf-8"))
            lista, finales = turnos(debate)
            historia.append(Paragraph(
                f"{TEMAS_TXT[tema]} · debate {debate['repeticion']} de {len(ficheros)} · abre {NOMBRE[debate['abre']]}",
                st_debate))
            for i, (p, texto) in enumerate(lista):
                ronda = i // 2 + 1
                historia.append(KeepTogether([
                    Paragraph(f"RONDA {ronda} · {escape(NOMBRE[p]).upper()}",
                              ParagraphStyle("q", parent=st_quien, textColor=color[p])),
                    Paragraph(escape(texto.strip()).replace("\n", "<br/>"), st_texto)]))
            historia.append(bloque_notas(finales, a, b, color))
    doc.build(historia, onFirstPage=fondo, onLaterPages=fondo)
    return ruta


if __name__ == "__main__":
    puntuaciones = pd.read_json(PUNTUACIONES, lines=True)
    puntuaciones = puntuaciones[puntuaciones.valido]
    for pareja in PAREJAS:
        print("Generado:", generar(pareja, puntuaciones))
