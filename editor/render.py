"""Renderização com ffmpeg: corte mestre (com zoom) e versões por formato."""
import json
import os
import subprocess

FORMATOS = {
    "reels":    {"nome": "Reels / TikTok / Shorts / Stories (9:16)", "w": 1080, "h": 1920},
    "feed":     {"nome": "Feed Instagram / Facebook (4:5)",          "w": 1080, "h": 1350},
    "quadrado": {"nome": "Quadrado (1:1)",                            "w": 1080, "h": 1080},
    "youtube":  {"nome": "YouTube / LinkedIn (16:9)",                 "w": 1920, "h": 1080},
}

from .legendas import FONTES_DIR  # fonte da marca, dentro do projeto


def _rodar(cmd, cwd=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg falhou:\n" + r.stderr[-3000:])
    return r


def info_video(caminho):
    r = _rodar(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", caminho])
    d = json.loads(r.stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []):
        if "rotation" in sd:
            rot = abs(int(float(sd["rotation"])))
    if rot in (90, 270):
        w, h = h, w
    tem_audio = any(s["codec_type"] == "audio" for s in d["streams"])
    return {"w": w, "h": h, "duracao": float(d["format"]["duration"]), "audio": tem_audio}


def render_mestre(entrada, trechos, saida, w, h, zoom: float = 1.12, tem_audio=True):
    """Junta os trechos mantidos; alterna enquadramento normal e 'punch-in' a cada corte."""
    w2, h2 = w - w % 2, h - h % 2
    partes, rotulos = [], []
    for i, (a, b) in enumerate(trechos):
        z = zoom if (i % 2 == 1 and zoom > 1.0) else 1.0
        vf = f"[0:v]trim=start={a}:end={b},setpts=PTS-STARTPTS"
        if z > 1.0:
            vf += f",crop=iw/{z}:ih/{z}"
        vf += f",scale={w2}:{h2},setsar=1,fps=30[v{i}]"
        partes.append(vf)
        rot = f"[v{i}]"
        if tem_audio:
            d = b - a
            f = min(0.015, d / 4)
            partes.append(f"[0:a]atrim=start={a}:end={b},asetpts=PTS-STARTPTS,"
                          f"afade=t=in:d={f},afade=t=out:st={d - f:.3f}:d={f}[a{i}]")
            rot += f"[a{i}]"
        rotulos.append(rot)
    n = len(trechos)
    partes.append("".join(rotulos) + f"concat=n={n}:v=1:a={1 if tem_audio else 0}"
                  + ("[vo][ao0]" if tem_audio else "[vo]"))
    if tem_audio:
        # volume padrão de redes sociais (~ -14 LUFS)
        partes.append("[ao0]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[ao]")
    script = saida + ".filtro.txt"
    with open(script, "w") as f:
        f.write(";\n".join(partes))
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", entrada, "-filter_complex_script", script,
           "-map", "[vo]"]
    if tem_audio:
        cmd += ["-map", "[ao]", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", saida]
    _rodar(cmd)
    os.remove(script)


def render_formato(mestre, saida, W, H, ass_arquivo=None, foco_x: float = 0.5, foco_y: float = 0.35,
                   modo: str = "auto", musica=None, volume_musica: float = 0.12):
    """Reenquadra para W x H e queima a legenda.

    modo: 'cortar' (preenche cortando as bordas), 'desfoque' (vídeo inteiro com fundo desfocado)
          ou 'auto' (corta quando o destino é mais estreito; desfoca quando é mais largo).
    """
    info = info_video(mestre)
    ar_src, ar_dst = info["w"] / info["h"], W / H
    if modo == "auto":
        modo = "cortar" if ar_dst <= ar_src * 1.02 else "desfoque"

    cobrir = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}:x=(iw-{W})*{foco_x}:y=(ih-{H})*{foco_y}"
    if modo == "cortar":
        vf = f"[0:v]{cobrir},setsar=1"
    else:
        vf = (f"[0:v]split[bg][fg];[bg]{cobrir},boxblur=30:3,eq=brightness=-0.12[bgb];"
              f"[fg]scale={W}:{H}:force_original_aspect_ratio=decrease[fgs];"
              f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1")
    pasta = os.path.dirname(os.path.abspath(saida))
    if ass_arquivo:
        vf += f",ass={os.path.basename(ass_arquivo)}:fontsdir={FONTES_DIR}"
    vf += "[vo]"

    cmd = ["ffmpeg", "-y", "-v", "error", "-i", os.path.abspath(mestre)]
    mapa_audio = "0:a?"
    if musica and info["audio"]:
        cmd += ["-stream_loop", "-1", "-i", os.path.abspath(musica)]
        # "ducking": a música abaixa sozinha quando a pessoa fala
        vf += (f";[1:a]volume={volume_musica},aresample=48000[m];[0:a]asplit[voz][sc];"
               f"[m][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[md];"
               f"[voz][md]amix=inputs=2:duration=first:normalize=0[ao]")
        mapa_audio = "[ao]"
    cmd += ["-filter_complex", vf, "-map", "[vo]", "-map", mapa_audio,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest",
            os.path.abspath(saida)]
    _rodar(cmd, cwd=pasta)


def miniatura(video, saida, t=0.5):
    _rodar(["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", video, "-frames:v", "1", "-q:v", "3", saida])
