"""Legendas: .ass animada (palavra em destaque) para queimar no vídeo e .srt para subir nas redes."""
import functools
import os
import re

# Fonte da marca Pronto (Bricolage Grotesque ExtraBold, licença OFL) — fica na pasta fontes/ do projeto
FONTES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fontes")
FONTE_ARQUIVO = os.path.join(FONTES_DIR, "BricolageGrotesque-ExtraBold.ttf")
FONTE_NOME = "Bricolage Grotesque 96pt ExtraBold"  # nome completo: é assim que o libass encontra

TINTA = "&H000F1417&"  # #17140F, a "tinta" da marca (formato ASS: &HBBGGRR&)
ESTILOS = {
    # nome: cor da caixinha atrás da palavra falada
    "amarelo": "&H003FD2FF&",  # #FFD23F
    "verde": "&H007FC44C&",    # #4CC47F
    "rosa": "&H00936BFF&",     # #FF6B93
    "branco": "&H00FFFFFF&",
}


@functools.lru_cache(maxsize=1)
def _metricas():
    """Larguras das letras da fonte, para saber onde desenhar a caixinha atrás da palavra."""
    from fontTools.ttLib import TTFont
    f = TTFont(FONTE_ARQUIVO)
    os2 = f["OS/2"]
    cmap = f.getBestCmap()
    hmtx = f["hmtx"].metrics
    larg = {chr(c): hmtx[g][0] for c, g in cmap.items()}
    # o libass ajusta o tamanho da fonte pela altura winAscent + winDescent
    return larg, os2.usWinAscent + os2.usWinDescent, os2.usWinAscent, os2.sCapHeight


def _largura(txt: str, tam: float) -> float:
    larg, altura_un, _, _ = _metricas()
    padrao = larg.get("N", 600)
    return sum(larg.get(c, padrao) for c in txt) * tam / altura_un


def _ts_ass(t: float) -> str:
    t = max(0.0, t)
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _ts_srt(t: float) -> str:
    t = max(0.0, t)
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _texto_legenda(txt: str) -> str:
    # Em legenda de rede social, ponto final e vírgula atrapalham; mantém ? e !
    txt = re.sub(r"[.,;:…]+$", "", txt)
    return txt.replace("{", "(").replace("}", ")")


def agrupar(palavras, max_palavras: int = 3, max_chars: int = 18, pausa_quebra: float = 0.45):
    """Agrupa palavras em blocos curtos (estilo Reels/TikTok)."""
    grupos, atual = [], []
    for i, (ini, fim, txt) in enumerate(palavras):
        if atual:
            chars = sum(len(w[2]) + 1 for w in atual) + len(txt)
            pausa = ini - atual[-1][1]
            fim_frase = re.search(r"[.?!…]$", atual[-1][2])
            if len(atual) >= max_palavras or chars > max_chars or pausa > pausa_quebra or fim_frase:
                grupos.append(atual); atual = []
        atual.append((ini, fim, txt))
    if atual:
        grupos.append(atual)
    return grupos


def _caixa(w: float, h: float, r: float) -> str:
    """Desenho ASS de um retângulo de cantos arredondados começando em (0,0)."""
    r = min(r, h / 2, w / 2)
    k = r * 0.45  # aproxima o arco com curva de Bézier
    f = lambda v: str(int(round(v)))
    return (f"m {f(r)} 0 l {f(w-r)} 0 b {f(w-k)} 0 {f(w)} {f(k)} {f(w)} {f(r)} "
            f"l {f(w)} {f(h-r)} b {f(w)} {f(h-k)} {f(w-k)} {f(h)} {f(w-r)} {f(h)} "
            f"l {f(r)} {f(h)} b {f(k)} {f(h)} 0 {f(h-k)} 0 {f(h-r)} "
            f"l 0 {f(r)} b 0 {f(k)} {f(k)} 0 {f(r)} 0")


def gerar_ass(palavras, largura: int, altura: int, destaque: str = "amarelo",
              maiusculas: bool = True, titulo: str | None = None, duracao_titulo: float = 3.0,
              com_legenda: bool = True) -> str:
    """Legenda no estilo da marca Pronto: palavras brancas com contorno escuro e a palavra
    falada no momento em tinta escura dentro de uma caixinha colorida (amarela por padrão)."""
    vertical = altura > largura
    base = min(largura, altura)
    fonte = int(base * (0.10 if vertical else 0.075))  # Bricolage tem entrelinha alta, por isso o número maior
    contorno = max(3, int(fonte * 0.08))
    margem_v = int(altura * (0.30 if vertical else 0.10))
    cor_caixa = ESTILOS.get(destaque, ESTILOS["amarelo"])
    max_palavras, max_chars = (3, 18) if vertical else (5, 32)
    margem_h = int(largura * 0.08)
    _, altura_un, asc_un, cap_un = _metricas()

    linhas = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {largura}", f"PlayResY: {altura}",
        "WrapStyle: 2", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Leg,{FONTE_NOME},{fonte},&H00FFFFFF,&H00FFFFFF,{TINTA},&H64000000,-1,0,0,0,100,100,0,0,1,"
        f"{contorno},{max(1, contorno // 2)},7,0,0,0,1",
        f"Style: Caixa,{FONTE_NOME},{fonte},{cor_caixa},{cor_caixa},{cor_caixa},{cor_caixa},0,0,0,0,100,100,0,0,1,"
        f"0,0,7,0,0,0,1",
        f"Style: Titulo,{FONTE_NOME},{int(fonte*0.9)},{TINTA},{TINTA},&H003FD2FF,&H003FD2FF,-1,0,0,0,100,100,0,0,3,"
        f"{int(fonte*0.3)},0,8,{margem_h},{margem_h},{int(altura*(0.12 if vertical else 0.07))},1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    if titulo:
        t = titulo.replace("{", "(").replace("}", ")")
        linhas.append(f"Dialogue: 2,{_ts_ass(0)},{_ts_ass(duracao_titulo)},Titulo,,0,0,0,,"
                      f"{{\\fad(150,250)}}{t}")

    grupos = agrupar(palavras, max_palavras, max_chars) if com_legenda else []
    eventos = []  # (inicio, fim, textos do bloco, palavra destacada)
    for gi, grupo in enumerate(grupos):
        # segura o último bloco na tela até o próximo (evita "piscar" sem legenda)
        prox = grupos[gi + 1][0][0] if gi + 1 < len(grupos) else grupo[-1][1] + 0.4
        fim_grupo = min(prox, grupo[-1][1] + 0.6)
        textos = [_texto_legenda(w[2]) for w in grupo]
        if maiusculas:
            textos = [x.upper() for x in textos]
        for i, (ini, fim, _) in enumerate(grupo):
            # cada palavra fica destacada do seu início até o início da próxima
            fim_ev = grupo[i + 1][0] if i + 1 < len(grupo) else fim_grupo
            eventos.append([ini, fim_ev, textos, i])

    # Nunca deixar duas legendas na tela ao mesmo tempo (ficariam uma em cima da outra).
    # Acontece quando o Whisper dá o mesmo início para duas palavras.
    eventos.sort(key=lambda e: e[0])
    for k, (ini, fim, textos, i) in enumerate(eventos):
        if k + 1 < len(eventos):
            fim = min(fim, eventos[k + 1][0])
        a, b = _ts_ass(ini), _ts_ass(fim)
        if b <= a:  # descarta eventos que somem no arredondamento para centésimos
            continue
        # mede o bloco; se não couber na largura, diminui a letra
        tam = float(fonte)
        espaco_un = 0.32
        larguras = [_largura(x, tam) for x in textos]
        total = sum(larguras) + tam * espaco_un * (len(textos) - 1)
        if total > largura - 2 * margem_h:
            tam *= (largura - 2 * margem_h) / total
            larguras = [_largura(x, tam) for x in textos]
            total = sum(larguras) + tam * espaco_un * (len(textos) - 1)
        esc = tam / altura_un
        topo = altura - margem_v - asc_un * esc  # topo da linha (a base das letras fica em altura - margem_v)
        linha_base = altura - margem_v
        cap = cap_un * esc
        folga_x, folga_y = tam * 0.16, tam * 0.13
        x = (largura - total) / 2
        fs = f"\\fs{tam:.0f}" if abs(tam - fonte) >= 1 else ""
        for j, (txt, w) in enumerate(zip(textos, larguras)):
            if j == i:
                bx, by = x - folga_x, linha_base - cap - folga_y
                bw, bh = w + 2 * folga_x, cap + 2 * folga_y
                linhas.append(f"Dialogue: 0,{a},{b},Caixa,,0,0,0,,{{\\an7\\pos({bx:.0f},{by:.0f})\\p1}}"
                              f"{_caixa(bw, bh, tam * 0.2)}{{\\p0}}")
                cor = f"\\1c{TINTA}\\bord0\\shad0"
            else:
                cor = ""
            linhas.append(f"Dialogue: 1,{a},{b},Leg,,0,0,0,,{{\\an7\\pos({x:.0f},{topo:.0f}){fs}{cor}}}{txt}")
            x += w + tam * espaco_un
    return "\n".join(linhas) + "\n"


def gerar_srt(palavras, max_palavras: int = 7) -> str:
    blocos = agrupar(palavras, max_palavras=max_palavras, max_chars=42)
    out = []
    for n, g in enumerate(blocos, 1):
        texto = " ".join(w[2] for w in g)
        out.append(f"{n}\n{_ts_srt(g[0][0])} --> {_ts_srt(g[-1][1])}\n{texto}\n")
    return "\n".join(out)
