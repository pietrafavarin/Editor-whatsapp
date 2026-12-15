"""Transcrição com marcação de tempo por palavra (faster-whisper, roda em CPU)."""
from dataclasses import dataclass, asdict
import os

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

# Whisper costuma "limpar" vícios de linguagem; o prompt inicial ajuda a mantê-los
# na transcrição para que possam ser cortados.
PROMPT_INICIAL = "Hã, é, então, tipo, né, ahn... Bom, vamos lá."

_modelos = {}


@dataclass
class Palavra:
    inicio: float
    fim: float
    texto: str       # texto original, com pontuação
    prob: float = 1.0

    def to_dict(self):
        return asdict(self)


def _audio_16k(caminho):
    """Extrai o áudio com o ffmpeg do sistema (mono, 16 kHz, float32)."""
    import subprocess
    import numpy as np
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", caminho, "-vn", "-ac", "1", "-ar", "16000",
                        "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.float32)


def transcrever(caminho_video: str, modelo: str = "small", idioma: str = "pt") -> list[Palavra]:
    from faster_whisper import WhisperModel

    if modelo not in _modelos:
        _modelos[modelo] = WhisperModel(modelo, device="cpu", compute_type="int8")
    m = _modelos[modelo]
    segmentos, _info = m.transcribe(
        _audio_16k(caminho_video),
        language=idioma,
        word_timestamps=True,
        initial_prompt=PROMPT_INICIAL,
        condition_on_previous_text=False,
    )
    palavras = []
    for seg in segmentos:
        for w in seg.words or []:
            txt = w.word.strip()
            if not txt:
                continue
            # "90" + "%" vira "90%" (e pontuação solta gruda na palavra anterior)
            if palavras and (txt in {"%", "?", "!", ".", ",", "…"} or txt.startswith("%")):
                palavras[-1].texto += txt
                palavras[-1].fim = float(w.end)
                continue
            palavras.append(Palavra(float(w.start), float(w.end), txt, float(w.probability)))
    return palavras
