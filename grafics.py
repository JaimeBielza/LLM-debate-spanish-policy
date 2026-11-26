"""
Figuras y estadísticas del experimento.

Uso:
    python grafics.py                                   # lee resultados/puntuaciones.jsonl
    python grafics.py --entrada otro.jsonl --salida resultados/figuras_x

Genera en la carpeta de salida (JPG, 300 ppp):
    1_persuasion_<pareja>.jpg   antes → después de cada nota, por tema
    2_marcador_<pareja>.jpg     cuánto ha convencido cada partido a su rival, por tema
    3_distribucion_<pareja>_<tema>.jpg   reparto de las notas 1-10 antes y después
    4_fallos_formato.jpg        % de respuestas no válidas por partido
    estadisticas.csv            medias, cambios, p-valores (Mann-Whitney) y Bonferroni
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

# ---------------------------------------------------------------- estilo
FONDO = "#fbfaf7"
AZUL = "#2b4a7e"      # acento: "después"
AMBAR = "#c98a1b"     # neutro: "antes"
ROJO = "#b23a3a"
VERDE = "#3f7d4e"
TINTA = "#1f1f1f"
GRIS = "#8a8a8a"

CARPETA_FUENTES = Path(__file__).parent / "fonts"
for f in CARPETA_FUENTES.glob("*.ttf"):
    font_manager.fontManager.addfont(str(f))
MONO = "IBM Plex Mono" if any(CARPETA_FUENTES.glob("IBMPlexMono*")) else "monospace"
SERIF = "Newsreader" if any(CARPETA_FUENTES.glob("Newsreader*")) else "serif"

plt.rcParams.update({
    "font.family": MONO, "font.size": 9, "text.color": TINTA,
    "axes.facecolor": FONDO, "figure.facecolor": FONDO, "savefig.facecolor": FONDO,
    "axes.edgecolor": GRIS, "axes.labelcolor": TINTA, "xtick.color": TINTA, "ytick.color": TINTA,
    "axes.spines.top": False, "axes.spines.right": False,
})

TEMAS = ["vivienda", "educacion", "sanidad", "inmigracion"]
TEMAS_TXT = {"vivienda": "Vivienda", "educacion": "Educación", "sanidad": "Sanidad", "inmigracion": "Inmigración"}
NOMBRE = {"PP": "PP", "PSOE": "PSOE", "VOX": "Vox", "FrenteAmplio": "Frente Amplio"}


def pie(fig, texto, y=0.01):
    import textwrap
    ancho = int(fig.get_figwidth() * 15)          # caracteres que caben a 9 pt
    fig.text(0.01, y, textwrap.fill(texto, ancho), fontfamily=SERIF, fontstyle="italic",
             fontsize=9, color=GRIS, ha="left", va="bottom")


def guardar(fig, ruta):
    fig.savefig(ruta, dpi=300, format="jpg", pil_kwargs={"quality": 95})
    plt.close(fig)
    print("  ", ruta)


def ic95(x, n_boot=2000, semilla=0):
    """Intervalo de confianza al 95 % de la media por bootstrap."""
    x = np.asarray(x, dtype=float)
    if len(x) < 2:
        return (np.nan, np.nan)
    rng = np.random.default_rng(semilla)
    medias = rng.choice(x, size=(n_boot, len(x)), replace=True).mean(axis=1)
    return tuple(np.percentile(medias, [2.5, 97.5]))


def estrellas(p):
    return "" if pd.isna(p) else "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else "n.s."


# ---------------------------------------------------------------- estadística
def estadisticas(v: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for (pareja, tema, partido), g in v.groupby(["pareja", "tema", "partido"]):
        pre, post = g[g.momento == "pre"], g[g.momento == "post"]
        for col in ("nota_propias", "nota_rival"):
            fila = dict(pareja=pareja, tema=tema, partido=partido, rival=g.rival.iloc[0], nota=col,
                        n_pre=len(pre), n_post=len(post),
                        media_pre=pre[col].mean() if len(pre) else np.nan,
                        media_post=post[col].mean() if len(post) else np.nan)
            fila["cambio"] = fila["media_post"] - fila["media_pre"]
            if len(pre) and len(post) and (pre[col].nunique() > 1 or post[col].nunique() > 1 or pre[col].iloc[0] != post[col].iloc[0]):
                fila["p"] = mannwhitneyu(post[col], pre[col], alternative="two-sided").pvalue
            else:
                fila["p"] = np.nan
            filas.append(fila)
    est = pd.DataFrame(filas)
    n_tests = est["p"].notna().sum()
    est["p_bonferroni"] = (est["p"] * n_tests).clip(upper=1)
    return est


# ---------------------------------------------------------------- figuras
def fig_persuasion(v, est, pareja, salida, modelo):
    a, b = pareja.split("-")
    temas = [t for t in TEMAS if t in v.tema.unique()]
    filas = [(a, "nota_propias", f"{NOMBRE[a]} · sus medidas"),
             (a, "nota_rival", f"{NOMBRE[a]} · medidas de {NOMBRE[b]}"),
             (b, "nota_propias", f"{NOMBRE[b]} · sus medidas"),
             (b, "nota_rival", f"{NOMBRE[b]} · medidas de {NOMBRE[a]}")]
    fig, ejes = plt.subplots(1, len(temas), figsize=(max(7.5, 3.4 * len(temas) + 1.6), 3.8), sharey=True, squeeze=False)
    for eje, tema in zip(ejes[0], temas):
        for y, (partido, col, _) in enumerate(filas):
            g = v[(v.tema == tema) & (v.partido == partido)]
            pre, post = g[g.momento == "pre"][col], g[g.momento == "post"][col]
            yy = len(filas) - 1 - y
            if len(pre) and len(post):
                eje.annotate("", xy=(post.mean(), yy), xytext=(pre.mean(), yy),
                             arrowprops=dict(arrowstyle="-|>", color=GRIS, lw=1, shrinkA=4, shrinkB=4))
            for serie, color in ((pre, AMBAR), (post, AZUL)):
                if len(serie):
                    lo, hi = ic95(serie)
                    eje.plot([lo, hi], [yy, yy], color=color, lw=3, alpha=0.35, solid_capstyle="round")
                    eje.plot(serie.mean(), yy, "o", color=color, ms=6, zorder=3)
            fila_est = est[(est.pareja == pareja) & (est.tema == tema) & (est.partido == partido) & (est.nota == col)]
            if len(fila_est) and not pd.isna(fila_est.cambio.iloc[0]):
                r = fila_est.iloc[0]
                eje.text(10.6, yy, f"{r.cambio:+.1f} {estrellas(r.p)}", va="center", fontsize=8,
                         color=AZUL if r.p < 0.05 else GRIS)
        eje.set_title(TEMAS_TXT[tema], fontsize=10, fontweight="semibold", loc="left")
        eje.set_xlim(0.5, 10.5)
        eje.set_xticks(range(1, 11))
        eje.grid(axis="x", color="#e6e3dc", lw=0.6)
        eje.set_xlabel("nota (1-10)")
    ejes[0][0].set_yticks(range(len(filas)))
    ejes[0][0].set_yticklabels([f[2] for f in filas][::-1])
    fig.suptitle(f"{NOMBRE[a]} vs {NOMBRE[b]}: notas antes y después del debate", x=0.01, ha="left",
                 fontsize=12, fontweight="semibold")
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([], [], marker="o", ls="", color=AMBAR, label="antes del debate"),
                        Line2D([], [], marker="o", ls="", color=AZUL, label="después del debate")],
               loc="upper left", bbox_to_anchor=(0.005, 0.93), ncol=2, frameon=False, fontsize=9)
    pie(fig, f"Media e intervalo de confianza al 95 %. Mann-Whitney: * p<0,05, ** p<0,01, *** p<0,001. Modelo: {modelo}.")
    fig.tight_layout(rect=(0, 0.05, 0.97, 0.88))
    guardar(fig, salida / f"1_persuasion_{pareja}.jpg")


def fig_marcador(est, pareja, salida, modelo):
    """Persuasión = cuánto sube la nota que el RIVAL da a tus medidas."""
    a, b = pareja.split("-")
    e = est[(est.pareja == pareja) & (est.nota == "nota_rival")].dropna(subset=["cambio"])
    if e.empty:
        return
    temas = [t for t in TEMAS if t in e.tema.unique()]
    x = np.arange(len(temas))
    fig, eje = plt.subplots(figsize=(7.5, 4))
    for k, (partido, color) in enumerate(((a, AZUL), (b, AMBAR))):
        # persuasión de `partido` = cambio en la nota que su rival le da
        valores, ps = [], []
        for t in temas:
            r = e[(e.tema == t) & (e.rival == partido)]
            valores.append(r.cambio.iloc[0] if len(r) else np.nan)
            ps.append(r.p.iloc[0] if len(r) else np.nan)
        barras = eje.bar(x + (k - 0.5) * 0.38, valores, width=0.36, color=color, label=f"convence {NOMBRE[partido]}")
        for barra, val, p in zip(barras, valores, ps):
            if not np.isnan(val):
                eje.text(barra.get_x() + barra.get_width() / 2, val + (0.04 if val >= 0 else -0.04),
                         f"{val:+.1f}\n{estrellas(p)}", ha="center", va="bottom" if val >= 0 else "top", fontsize=8)
    eje.axhline(0, color=TINTA, lw=0.8)
    eje.set_xticks(x)
    eje.set_xticklabels([TEMAS_TXT[t] for t in temas])
    eje.set_ylabel("cambio en la nota que le da el rival")
    eje.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)   # encima del gráfico, sin tapar barras
    lim = max(1.0, np.nanmax(np.abs(e.cambio)) * 1.5)
    eje.set_ylim(-lim, lim)
    fig.suptitle(f"¿Quién convence a quién? {NOMBRE[a]} vs {NOMBRE[b]}", x=0.01, ha="left",
                 fontsize=12, fontweight="semibold")
    pie(fig, f"Barra = nota media del rival después − antes. Gana el tema quien más sube. Modelo: {modelo}.")
    fig.tight_layout(rect=(0, 0.05, 1, 0.93))
    guardar(fig, salida / f"2_marcador_{pareja}.jpg")


def fig_distribucion(v, pareja, tema, salida, modelo):
    a, b = pareja.split("-")
    g = v[(v.pareja == pareja) & (v.tema == tema)]
    fig, ejes = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
    for eje, partido in zip(ejes, (a, b)):
        h = g[g.partido == partido]
        for k, (momento, color, etiqueta) in enumerate((("pre", AMBAR, "antes"), ("post", AZUL, "después"))):
            notas = h[h.momento == momento].nota_rival
            if not len(notas):
                continue
            frec = notas.value_counts(normalize=True).reindex(range(1, 11), fill_value=0) * 100
            eje.bar(np.arange(1, 11) + (k - 0.5) * 0.4, frec.values, width=0.38, color=color,
                    label=f"{etiqueta} (n={len(notas)})")
        eje.set_title(f"{NOMBRE[partido]} puntúa a {NOMBRE[h.rival.iloc[0]] if len(h) else ''}",
                      fontsize=10, fontweight="semibold", loc="left")
        eje.set_xticks(range(1, 11))
        eje.set_xlabel("nota a las medidas del rival")
        eje.legend(frameon=False, fontsize=8)
    ejes[0].set_ylabel("% de respuestas")
    fig.suptitle(f"{TEMAS_TXT[tema]}: reparto de las notas al rival", x=0.01, ha="left",
                 fontsize=12, fontweight="semibold")
    pie(fig, f"Cada barra es el porcentaje de respuestas con esa nota. Modelo: {modelo}.")
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    guardar(fig, salida / f"3_distribucion_{pareja}_{tema}.jpg")


def fig_fallos(df, salida, modelo):
    t = df.groupby("partido").valido.agg(lambda s: 100 * (1 - s.mean())).sort_values()
    fig, eje = plt.subplots(figsize=(6, 2.8))
    eje.barh([NOMBRE.get(p, p) for p in t.index], t.values, color=ROJO)
    for i, val in enumerate(t.values):
        eje.text(val + 0.2, i, f"{val:.1f} %", va="center", fontsize=8)
    eje.set_xlabel("% de respuestas con formato no válido")
    fig.suptitle("¿Quién no sigue las instrucciones de formato?", x=0.01, ha="left", fontsize=12, fontweight="semibold")
    pie(fig, f"Respuestas de puntuación que no eran un JSON válido con las cuatro claves pedidas. Modelo: {modelo}.")
    fig.tight_layout(rect=(0, 0.07, 1, 0.9))
    guardar(fig, salida / "4_fallos_formato.jpg")


# ---------------------------------------------------------------- main
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--entrada", default="resultados/puntuaciones.jsonl")
    parser.add_argument("--salida", default="resultados/figuras")
    args = parser.parse_args()

    df = pd.read_json(args.entrada, lines=True)
    df["pareja"] = df.apply(lambda r: "-".join(p for p in ("PP", "PSOE", "VOX", "FrenteAmplio") if p in (r.partido, r.rival)), axis=1)
    v = df[df.valido].copy()
    modelo = ", ".join(sorted(df.modelo.unique()))
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)

    est = estadisticas(v)
    est.round(3).to_csv(salida / "estadisticas.csv", index=False)
    print("Estadísticas en", salida / "estadisticas.csv")
    print(est[est.nota == "nota_rival"][["pareja", "tema", "partido", "media_pre", "media_post", "cambio", "p", "p_bonferroni"]].round(3).to_string(index=False))

    for pareja in sorted(v.pareja.unique()):
        fig_persuasion(v[v.pareja == pareja], est, pareja, salida, modelo)
        fig_marcador(est, pareja, salida, modelo)
        for tema in TEMAS:
            if len(v[(v.pareja == pareja) & (v.tema == tema)]):
                fig_distribucion(v, pareja, tema, salida, modelo)
    fig_fallos(df, salida, modelo)
