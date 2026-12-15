"""Legendas: .ass animada (palavra em destaque) para queimar no vídeo e .srt para subir nas redes."""
import re

ESTILOS = {
    # nome: cor de destaque (formato ASS: &HBBGGRR&)
    "amarelo": "&H0000E5FF&",
    "verde": "&H0066FF33&",
    "rosa": "&H00B469FF&",
    "branco": "&H00FFFFFF&",
}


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


def gerar_ass(palavras, largura: int, altura: int, destaque: str = "amarelo",
              maiusculas: bool = True, titulo: str | None = None, duracao_titulo: float = 3.0,
              com_legenda: bool = True) -> str:
    vertical = altura > largura
    base = min(largura, altura)
    fonte = int(base * (0.085 if vertical else 0.062))
    contorno = max(3, int(fonte * 0.09))
    margem_v = int(altura * (0.30 if vertical else 0.10))
    cor_dest = ESTILOS.get(destaque, ESTILOS["amarelo"])
    max_palavras, max_chars = (3, 18) if vertical else (5, 32)

    linhas = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {largura}", f"PlayResY: {altura}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Leg,Inter,{fonte},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,"
        f"{contorno},{max(1, contorno // 2)},2,{int(largura*0.08)},{int(largura*0.08)},{margem_v},1",
        f"Style: Titulo,Inter,{int(fonte*0.9)},&H00000000,&H00000000,&H00FFFFFF,&H00FFFFFF,-1,0,0,0,100,100,0,0,3,"
        f"{int(fonte*0.35)},0,8,{int(largura*0.08)},{int(largura*0.08)},{int(altura*(0.12 if vertical else 0.07))},1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    if titulo:
        t = titulo.replace("{", "(").replace("}", ")")
        linhas.append(f"Dialogue: 1,{_ts_ass(0)},{_ts_ass(duracao_titulo)},Titulo,,0,0,0,,"
                      f"{{\\fad(150,250)}}{t}")

    grupos = agrupar(palavras, max_palavras, max_chars) if com_legenda else []
    eventos = []  # (inicio, fim, texto)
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
            partes = []
            for j, x in enumerate(textos):
                if j == i:
                    partes.append(f"{{\\c{cor_dest}\\fscx108\\fscy108}}{x}{{\\c&H00FFFFFF&\\fscx100\\fscy100}}")
                else:
                    partes.append(x)
            pop = "{\\fscx92\\fscy92\\t(0,80,\\fscx100\\fscy100)}" if i == 0 else ""
            eventos.append([ini, fim_ev, pop + " ".join(partes)])

    # Nunca deixar duas legendas na tela ao mesmo tempo (o libass empilharia uma em cima da outra).
    # Acontece quando o Whisper dá o mesmo início para duas palavras.
    eventos.sort(key=lambda e: e[0])
    limpos = []
    for k, (ini, fim, txt) in enumerate(eventos):
        if k + 1 < len(eventos):
            fim = min(fim, eventos[k + 1][0])
        a, b = _ts_ass(ini), _ts_ass(fim)
        if b > a:  # descarta eventos que somem no arredondamento para centésimos
            limpos.append(f"Dialogue: 0,{a},{b},Leg,,0,0,0,,{txt}")
    linhas += limpos
    return "\n".join(linhas) + "\n"


def gerar_srt(palavras, max_palavras: int = 7) -> str:
    blocos = agrupar(palavras, max_palavras=max_palavras, max_chars=42)
    out = []
    for n, g in enumerate(blocos, 1):
        texto = " ".join(w[2] for w in g)
        out.append(f"{n}\n{_ts_srt(g[0][0])} --> {_ts_srt(g[-1][1])}\n{texto}\n")
    return "\n".join(out)
