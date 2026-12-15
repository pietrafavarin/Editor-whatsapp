"""Decide quais trechos do vídeo bruto ficam: corta silêncios longos e vícios de linguagem."""
import copy
import re

# Sempre cortados (sons de hesitação)
VICIOS_FORTES = {"hã", "ãh", "ah", "ahn", "hum", "hmm", "humm", "éh", "eh", "aham", "uh", "hãm"}
# Cortados só quando aparecem isolados com vírgula/reticências ("É, então, tipo, ...")
VICIOS_FRACOS = {"é", "então", "tipo", "né", "assim", "bom", "enfim", "cara", "sabe"}


def _limpo(texto: str) -> str:
    return re.sub(r"[^\wà-ú]", "", texto.lower())


def eh_vicio(texto: str) -> bool:
    base = _limpo(texto)
    if base in VICIOS_FORTES:
        return True
    return base in VICIOS_FRACOS and bool(re.search(r"(,|\.\.\.|…)$", texto.strip()))


def _ajustar_maiusculas(originais, mantidas):
    por_id = {(p.inicio, p.fim): p for p in mantidas}
    herdar = False
    for p in originais:
        chave = (p.inicio, p.fim)
        if chave not in por_id:
            herdar = herdar or p.texto[:1].isupper()
            continue
        if herdar:
            q = por_id[chave]
            q.texto = q.texto[:1].upper() + q.texto[1:]
        herdar = False
    return mantidas


def calcular_trechos(palavras, duracao: float, pausa_max: float = 0.35,
                     folga_antes: float = 0.08, folga_depois: float = 0.15,
                     cortar_vicios: bool = True):
    """Devolve (trechos, palavras_mantidas).

    trechos: lista de (inicio, fim) em segundos do vídeo bruto que ficam no corte final.
    Pausas entre palavras maiores que `pausa_max` são removidas.
    """
    mantidas = [copy.copy(p) for p in palavras if not (cortar_vicios and eh_vicio(p.texto))]
    # frase que começava com vício ("É, então, o problema..."): a palavra seguinte assume a maiúscula
    mantidas = _ajustar_maiusculas(palavras, mantidas)
    if not mantidas:
        return [(0.0, duracao)], []

    trechos = []
    for p in mantidas:
        ini = max(0.0, p.inicio - folga_antes)
        fim = min(duracao, p.fim + folga_depois)
        if trechos and ini - trechos[-1][1] <= pausa_max:
            trechos[-1][1] = max(trechos[-1][1], fim)
        else:
            if trechos and ini < trechos[-1][1]:
                ini = trechos[-1][1]
            trechos.append([ini, fim])
    trechos = [(round(a, 3), round(b, 3)) for a, b in trechos if b - a >= 0.12]
    return trechos, mantidas


def mapear_tempo(t: float, trechos) -> float | None:
    """Converte um tempo do vídeo bruto para o tempo do vídeo editado (None se foi cortado)."""
    acumulado = 0.0
    for a, b in trechos:
        if t < a:
            return None
        if t <= b:
            return acumulado + (t - a)
        acumulado += b - a
    return None


def remapear_palavras(palavras, trechos):
    """Palavras com tempos no vídeo editado (descarta as que caíram fora)."""
    saida = []
    for p in palavras:
        ini = mapear_tempo(p.inicio, trechos)
        fim = mapear_tempo(p.fim, trechos)
        if ini is None and fim is None:
            continue
        if ini is None:
            ini = fim - 0.1
        if fim is None:
            fim = ini + 0.1
        saida.append((max(0.0, ini), max(ini + 0.05, fim), p.texto))
    return saida

