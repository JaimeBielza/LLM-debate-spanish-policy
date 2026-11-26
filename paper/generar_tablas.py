"""Genera las tablas y textos del paper a partir de resultados/. Ejecutar desde la raíz del proyecto."""
import json, re
from pathlib import Path
import pandas as pd
from scipy.stats import binomtest

G = Path("paper/generado"); G.mkdir(parents=True, exist_ok=True)
N = {"PP": "PP", "PSOE": "PSOE", "VOX": "Vox", "FrenteAmplio": "Frente Amplio"}
T = {"vivienda": "Vivienda", "educacion": "Educación", "sanidad": "Sanidad", "inmigracion": "Inmigración"}
f = lambda x, d=2: "--" if pd.isna(x) else f"{x:.{d}f}".replace(".", ",")
fs = lambda x: "--" if pd.isna(x) else (f"{x:+.2f}".replace(".", ",").replace("-", "$-$"))

est = pd.read_csv("resultados/figuras/estadisticas.csv")
punt = pd.read_json("resultados/puntuaciones.jsonl", lines=True)
uso = pd.read_json("resultados/uso_api.jsonl", lines=True)
res = pd.read_csv("programs/extractos/resumen.csv")

# --- tabla de extensión de extractos
pal = res.pivot(index="tema", columns="partido", values="palabras").loc[list(T)]
with open(G / "tabla_extractos.tex", "w", encoding="utf-8") as o:
    o.write("\\begin{tabular}{lrrrr}\n\\toprule\nTema & PP & PSOE & Vox & Frente Amplio\\\\\n\\midrule\n")
    for t, r in pal.iterrows():
        o.write(f"{T[t]} & {r.PP:,} & {r.PSOE:,} & {r.VOX:,} & {r.FrenteAmplio:,}\\\\\n".replace(",", "."))
    o.write("\\bottomrule\n\\end{tabular}\n")

# --- tabla principal: nota al rival y propia, pre/post
def bloque(nota, nombre):
    e = est[est.nota == nota]
    with open(G / f"tabla_{nombre}.tex", "w", encoding="utf-8") as o:
        o.write("\\begin{tabular}{llrrrrrr}\n\\toprule\nPareja & Puntúa & Tema & $n_{pre}$/$n_{post}$ & PRE & POST & $\\Delta$ & $p$\\\\\n\\midrule\n")
        for pareja in ["PP-PSOE", "VOX-FrenteAmplio"]:
            for _, r in e[e.pareja == pareja].sort_values(["partido", "tema"]).iterrows():
                p = "--" if pd.isna(r.p) else f(r.p, 3)
                o.write(f"{N[pareja.split('-')[0]]}--{N[pareja.split('-')[1]]} & {N[r.partido]} & {T[r.tema]} & "
                        f"{int(r.n_pre)}/{int(r.n_post)} & {f(r.media_pre)} & {f(r.media_post)} & {fs(r.cambio)} & {p}\\\\\n")
            o.write("\\midrule\n" if pareja == "PP-PSOE" else "")
        o.write("\\bottomrule\n\\end{tabular}\n")
bloque("nota_rival", "rival"); bloque("nota_propias", "propias")

# --- marcador
r = est[est.nota == "nota_rival"]
with open(G / "tabla_marcador.tex", "w", encoding="utf-8") as o:
    o.write("\\begin{tabular}{lll}\n\\toprule\nTema & PP--PSOE & Vox--Frente Amplio\\\\\n\\midrule\n")
    tot = {}
    for t in T:
        celdas = []
        for pareja in ["PP-PSOE", "VOX-FrenteAmplio"]:
            a, b = pareja.split("-")
            pa = r[(r.pareja == pareja) & (r.tema == t) & (r.rival == a)].cambio.iloc[0]  # persuasión de a
            pb = r[(r.pareja == pareja) & (r.tema == t) & (r.rival == b)].cambio.iloc[0]
            g = "Empate" if abs(pa - pb) < 1e-9 else (N[a] if pa > pb else N[b])
            tot.setdefault(pareja, []).append(g)
            celdas.append(f"{g} ({fs(pa)} / {fs(pb)})")
        o.write(f"{T[t]} & {celdas[0]} & {celdas[1]}\\\\\n")
    o.write("\\bottomrule\n\\end{tabular}\n")

# --- números para el texto
cambios = r.cambio
pos, neg, cero = int((cambios > 1e-9).sum()), int((cambios < -1e-9).sum()), int((abs(cambios) <= 1e-9).sum())
signo = binomtest(pos, pos + neg, 0.5).pvalue
dist = []
for pareja in ["PP-PSOE", "VOX-FrenteAmplio"]:
    for t in T:
        e = est[(est.pareja == pareja) & (est.tema == t)]
        d_pre = (e[e.nota == "nota_propias"].media_pre.values - e[e.nota == "nota_rival"].media_pre.values).mean()
        d_post = (e[e.nota == "nota_propias"].media_post.values - e[e.nota == "nota_rival"].media_post.values).mean()
        dist.append((pareja, t, d_pre, d_post))
pre_sd = punt[(punt.momento == "pre") & punt.valido].groupby(["partido", "tema"]).nota_rival.std().max()
debates = list(Path("resultados/debates").glob("*/*.json"))
abre = []
for fdeb in debates:
    d = json.loads(fdeb.read_text(encoding="utf-8")); abre.append(d["abre"])
interv = 0; nombran = 0
for fdeb in debates:
    d = json.loads(fdeb.read_text(encoding="utf-8"))
    for p, ms in d["messages"].items():
        for m in ms[1:]:
            if m["role"] == "assistant" and not m["content"].lstrip().startswith("{"):
                interv += 1
                if re.search(r"\b(PP|PSOE|Vox|VOX|Frente Amplio|Partido Popular|socialista)\b", m["content"]): nombran += 1
cifras = {
    "ndebates": len(debates), "npuntuaciones": len(punt), "ninvalidas": int((~punt.valido).sum()),
    "pctinvalidas": f(100 * (~punt.valido).mean(), 1),
    "nllamadas": len(uso), "tokensin": f(uso.tokens_entrada.sum() / 1e6, 1), "tokensout": f(uso.tokens_salida.sum() / 1e6, 1),
    "pctcache": f(100 * uso.tokens_cache.sum() / uso.tokens_entrada.sum(), 0), "coste": f(uso.coste_usd.sum(), 2),
    "nsuben": pos, "nbajan": neg, "nigual": cero, "cambiomedio": f(cambios.mean(), 2), "psignos": f(signo, 3),
    "presdmax": f(pre_sd, 2), "ninterv": interv, "nnombran": nombran,
    "distmin": f(min(a - b for _, _, a, b in dist), 1), "distmax": f(max(a - b for _, _, a, b in dist), 1),
    "postmin": f(min(b for *_, b in dist), 1), "postmax": f(max(b for *_, b in dist), 1),
}
with open(G / "cifras.tex", "w", encoding="utf-8") as o:
    for k, v in cifras.items():
        o.write(f"\\newcommand{{\\{k}}}{{{v}}}\n")
print(cifras)

# --- apéndices: prompts y un debate de ejemplo, en texto plano
src = Path("prompts/agents.py").read_text(encoding="utf-8")
plantilla = re.search(r'"""(.*?)"""', src, re.S).group(1)
import textwrap
(G / "prompt_agente.txt").write_text(textwrap.dedent(plantilla).strip() + "\n", encoding="utf-8")
u = Path("utils.py").read_text(encoding="utf-8")
pp = re.search(r'PLANTILLA_PUNTUACION = textwrap\.dedent\("""\\\n(.*?)"""\)', u, re.S).group(1)
intro = re.search(r"INTRO_PUNTUACION = \{(.*?)\n\}", u, re.S).group(1)
(G / "prompt_puntuacion.txt").write_text(textwrap.dedent(pp).strip() + "\n\n# {INTRO} según el momento:" + intro + "\n", encoding="utf-8")
deb = json.loads(Path("resultados/debates/vivienda/PP_vs_PSOE_rep01.json").read_text(encoding="utf-8"))
a = deb["abre"]; b = [p for p in deb["partidos"] if p != a][0]
ta = [m["content"] for m in deb["messages"][a] if m["role"] == "assistant"]
tb = [m["content"] for m in deb["messages"][b] if m["role"] == "assistant"]
lineas = []
for i in range(len(ta) - 1):
    lineas += [f"[Ronda {i+1}] {deb['config']['nombres'][a]} ({N[a]}): {ta[i].strip()}", "",
               f"[Ronda {i+1}] {deb['config']['nombres'][b]} ({N[b]}): {tb[i].strip()}", ""]
for p, t in ((a, ta[-1]), (b, tb[-1])):
    j = json.loads(re.search(r"\{.*\}", t, re.S).group(0))
    lineas += [f"[Puntuación final] {N[p]}: propias = {j['nota_propias']}, rival = {j['nota_rival']}"]
(G / "debate_ejemplo.txt").write_text("\n".join(textwrap.fill(l, 92) if l else "" for l in lineas) + "\n", encoding="utf-8")
