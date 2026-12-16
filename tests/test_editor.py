from editor import legendas
from editor.pipeline import corrigir_palavras


def _tempos(ass):
    def t(s):
        h, m, x = s.split(":")
        return int(h) * 3600 + int(m) * 60 + float(x)
    # cada momento da legenda tem uma caixinha (camada 0) atrás da palavra falada
    ev = [l.split(",") for l in ass.splitlines() if l.startswith("Dialogue: 0") and ",Caixa," in l]
    return [(t(e[1]), t(e[2])) for e in ev]


def test_legendas_nunca_se_sobrepoem():
    # Whisper às vezes devolve o mesmo início para palavras seguidas
    palavras = [(0.0, 0.8, "Gente,"), (1.06, 1.11, "eu"), (1.06, 1.3, "acabei"), (1.3, 1.44, "de"),
                (1.44, 1.44, "x"), (1.44, 1.68, "fazer")]
    iv = _tempos(legendas.gerar_ass(palavras, 1080, 1920))
    assert iv and all(b[0] >= a[1] for a, b in zip(iv, iv[1:]))
    assert all(fim > ini for ini, fim in iv)


def test_corrigir_palavra_e_expressao():
    w = [(0, 1, "fiz"), (1, 2, "o"), (2, 3, "Goku,"), (3, 4, "só")]
    assert corrigir_palavras(w, "goku", "gloss")[0][2] == (2, 3, "gloss,")
    novas, n = corrigir_palavras(w, "o Goku", "um gloss")
    assert n == 1 and novas[1] == (1, 3, "um gloss,") and len(novas) == 3
    assert corrigir_palavras(w, "nada", "x")[1] == 0
