"""Banco de dados SQLite: clientes, pagamentos e vídeos processados."""
import os
import sqlite3
import threading
from datetime import datetime, timedelta

from . import config
import json

from .planos import EXTRAS, PLANOS, TESTE_GRATIS_VIDEOS

_lock = threading.Lock()


def _con():
    os.makedirs(config.DADOS, exist_ok=True)
    c = sqlite3.connect(os.path.join(config.DADOS, "clientes.db"), check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def iniciar():
    with _lock, _con() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS clientes (
            telefone TEXT PRIMARY KEY,
            nome TEXT,
            plano TEXT,
            ativo_ate TEXT,            -- ISO; NULL = nunca assinou
            mes_ref TEXT,              -- (não usado; mantido por compatibilidade)
            videos_mes INTEGER DEFAULT 0, -- vídeos usados no período pago atual (zera a cada pagamento)
            videos_gratis_usados INTEGER DEFAULT 0,
            extras INTEGER DEFAULT 0,  -- vídeos extras comprados
            criado_em TEXT
        );
        CREATE TABLE IF NOT EXISTS pagamentos (
            id TEXT PRIMARY KEY,       -- id no Mercado Pago (ou 'manual-...')
            telefone TEXT,
            plano TEXT,
            valor REAL,
            status TEXT,
            criado_em TEXT
        );
        CREATE TABLE IF NOT EXISTS trabalhos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telefone TEXT,
            tipo TEXT,                 -- 'editar' ou 'refazer'
            media_id TEXT,
            opcoes TEXT,               -- JSON
            status TEXT,               -- fila, processando, pronto, erro
            pasta TEXT,
            relatorio TEXT,            -- JSON
            erro TEXT,
            criado_em TEXT,
            concluido_em TEXT
        );
        CREATE TABLE IF NOT EXISTS mensagens (
            id TEXT PRIMARY KEY,       -- id da mensagem do WhatsApp (evita processar 2x)
            telefone TEXT,
            criado_em TEXT
        );
        """)
        # colunas novas em bancos já existentes
        existentes = {r[1] for r in c.execute("PRAGMA table_info(clientes)")}
        for col, tipo in (("cor", "TEXT DEFAULT 'amarelo'"), ("maiusculas", "INTEGER DEFAULT 1"),
                          ("foco_x", "REAL DEFAULT 0.5"), ("total_videos", "INTEGER DEFAULT 0"),
                          ("ultimo_lembrete", "TEXT")):
            if col not in existentes:
                c.execute(f"ALTER TABLE clientes ADD COLUMN {col} {tipo}")


def _agora():
    return datetime.now()


def cliente(telefone, nome=None):
    with _lock, _con() as c:
        r = c.execute("SELECT * FROM clientes WHERE telefone=?", (telefone,)).fetchone()
        if r is None:
            c.execute("INSERT INTO clientes (telefone, nome, criado_em) VALUES (?,?,?)",
                      (telefone, nome, _agora().isoformat()))
            r = c.execute("SELECT * FROM clientes WHERE telefone=?", (telefone,)).fetchone()
        elif nome and not r["nome"]:
            c.execute("UPDATE clientes SET nome=? WHERE telefone=?", (nome, telefone))
        return dict(r)


def mensagem_nova(msg_id, telefone) -> bool:
    """True se a mensagem ainda não foi vista (a Meta às vezes reenvia)."""
    with _lock, _con() as c:
        try:
            c.execute("INSERT INTO mensagens VALUES (?,?,?)", (msg_id, telefone, _agora().isoformat()))
            return True
        except sqlite3.IntegrityError:
            return False


def situacao(telefone):
    """Diz se o cliente pode mandar vídeo agora e por quê."""
    cl = cliente(telefone)
    usados = cl["videos_mes"] or 0
    ativo = bool(cl["ativo_ate"]) and datetime.fromisoformat(cl["ativo_ate"]) >= _agora()
    if ativo:
        limite = PLANOS[cl["plano"]]["videos_mes"]
        restantes = limite - usados + cl["extras"]
        return {"pode": restantes > 0, "motivo": "ativo" if restantes > 0 else "limite",
                "restantes": max(0, restantes), "limite": limite, "plano": cl["plano"],
                "ativo_ate": cl["ativo_ate"]}
    if not cl["ativo_ate"]:
        gratis = TESTE_GRATIS_VIDEOS - cl["videos_gratis_usados"]
        if gratis > 0:
            return {"pode": True, "motivo": "teste", "restantes": gratis}
        return {"pode": False, "motivo": "teste_acabou", "restantes": 0}
    return {"pode": False, "motivo": "vencido", "restantes": 0, "ativo_ate": cl["ativo_ate"]}


def registrar_uso(telefone):
    sit = situacao(telefone)
    with _lock, _con() as c:
        if sit["motivo"] == "teste":
            c.execute("UPDATE clientes SET videos_gratis_usados = videos_gratis_usados + 1, "
                      "total_videos = total_videos + 1 WHERE telefone=?", (telefone,))
            return
        r = c.execute("SELECT mes_ref, videos_mes, extras, plano FROM clientes WHERE telefone=?",
                      (telefone,)).fetchone()
        usados = r["videos_mes"] or 0
        limite = PLANOS[r["plano"]]["videos_mes"]
        if usados >= limite and r["extras"] > 0:
            c.execute("UPDATE clientes SET extras = extras - 1 WHERE telefone=?", (telefone,))
        else:
            c.execute("UPDATE clientes SET videos_mes=? WHERE telefone=?", (usados + 1, telefone))
        c.execute("UPDATE clientes SET total_videos = total_videos + 1 WHERE telefone=?", (telefone,))


def ativar(telefone, plano, pagamento_id, valor, dias=None):
    """Ativa/renova. Renovação antes do vencimento soma os dias ao fim atual."""
    dias = dias or PLANOS[plano]["dias"]
    cl = cliente(telefone)
    with _lock, _con() as c:
        if c.execute("SELECT 1 FROM pagamentos WHERE id=? AND status='aprovado'", (pagamento_id,)).fetchone():
            return False  # já creditado
        base = _agora()
        if cl["ativo_ate"] and datetime.fromisoformat(cl["ativo_ate"]) > base:
            base = datetime.fromisoformat(cl["ativo_ate"])
        fim = (base + timedelta(days=dias)).replace(hour=23, minute=59, second=0, microsecond=0)
        # cada pagamento libera de novo todos os vídeos do plano
        c.execute("UPDATE clientes SET plano=?, ativo_ate=?, videos_mes=0 WHERE telefone=?",
                  (plano, fim.isoformat(), telefone))
        c.execute("INSERT OR REPLACE INTO pagamentos VALUES (?,?,?,?,?,?)",
                  (pagamento_id, telefone, plano, valor, "aprovado", _agora().isoformat()))
        return True


def desativar(telefone):
    with _lock, _con() as c:
        c.execute("UPDATE clientes SET ativo_ate=? WHERE telefone=?",
                  ((_agora() - timedelta(minutes=1)).isoformat(), telefone))


def listar():
    with _lock, _con() as c:
        return [dict(r) for r in c.execute("SELECT * FROM clientes ORDER BY ativo_ate DESC")]


def vencendo(em_dias=3):
    lim = (_agora() + timedelta(days=em_dias)).isoformat()
    with _lock, _con() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM clientes WHERE ativo_ate BETWEEN ? AND ?", (_agora().isoformat(), lim))]


def comprar_extra(telefone, pacote, pagamento_id, valor):
    with _lock, _con() as c:
        if c.execute("SELECT 1 FROM pagamentos WHERE id=? AND status='aprovado'", (pagamento_id,)).fetchone():
            return False
        c.execute("UPDATE clientes SET extras = extras + ? WHERE telefone=?", (EXTRAS[pacote]["videos"], telefone))
        c.execute("INSERT OR REPLACE INTO pagamentos VALUES (?,?,?,?,?,?)",
                  (pagamento_id, telefone, pacote, valor, "aprovado", _agora().isoformat()))
        return True


def salvar_preferencia(telefone, **campos):
    permitidos = {"cor", "maiusculas", "foco_x"}
    with _lock, _con() as c:
        for k, v in campos.items():
            if k in permitidos:
                c.execute(f"UPDATE clientes SET {k}=? WHERE telefone=?", (v, telefone))


# ---------- fila de trabalhos (sobrevive a reinício do servidor) ----------

def novo_trabalho(telefone, tipo, media_id=None, opcoes=None):
    with _lock, _con() as c:
        cur = c.execute("INSERT INTO trabalhos (telefone, tipo, media_id, opcoes, status, criado_em) "
                        "VALUES (?,?,?,?, 'fila', ?)",
                        (telefone, tipo, media_id, json.dumps(opcoes or {}, ensure_ascii=False),
                         _agora().isoformat()))
        return cur.lastrowid


def trabalho(tid):
    with _lock, _con() as c:
        r = c.execute("SELECT * FROM trabalhos WHERE id=?", (tid,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["opcoes"] = json.loads(d["opcoes"] or "{}")
    d["relatorio"] = json.loads(d["relatorio"]) if d["relatorio"] else None
    return d


def atualizar_trabalho(tid, **campos):
    if "relatorio" in campos and not isinstance(campos["relatorio"], (str, type(None))):
        campos["relatorio"] = json.dumps(campos["relatorio"], ensure_ascii=False)
    if campos.get("status") in ("pronto", "erro"):
        campos["concluido_em"] = _agora().isoformat()
    sets = ", ".join(f"{k}=?" for k in campos)
    with _lock, _con() as c:
        c.execute(f"UPDATE trabalhos SET {sets} WHERE id=?", (*campos.values(), tid))


def pendentes():
    """Trabalhos que estavam na fila (ou no meio) quando o servidor parou."""
    with _lock, _con() as c:
        c.execute("UPDATE trabalhos SET status='fila' WHERE status='processando'")
        return [r[0] for r in c.execute("SELECT id FROM trabalhos WHERE status='fila' ORDER BY id")]


def na_fila(telefone):
    with _lock, _con() as c:
        return c.execute("SELECT COUNT(*) FROM trabalhos WHERE telefone=? AND status IN ('fila','processando')",
                         (telefone,)).fetchone()[0]


def ultimo_pronto(telefone, horas):
    lim = (_agora() - timedelta(hours=horas)).isoformat()
    with _lock, _con() as c:
        r = c.execute("SELECT id FROM trabalhos WHERE telefone=? AND status='pronto' AND tipo='editar' "
                      "AND concluido_em >= ? AND pasta IS NOT NULL ORDER BY id DESC LIMIT 1",
                      (telefone, lim)).fetchone()
    return trabalho(r[0]) if r else None


def pastas_antigas(horas):
    lim = (_agora() - timedelta(hours=horas)).isoformat()
    with _lock, _con() as c:
        return [dict(r) for r in c.execute(
            "SELECT id, pasta FROM trabalhos WHERE pasta IS NOT NULL AND concluido_em < ?", (lim,))]


def estatisticas():
    mes = _agora().strftime("%Y-%m")
    with _lock, _con() as c:
        um = lambda q, *a: c.execute(q, a).fetchone()[0]  # noqa: E731
        return {
            "clientes": um("SELECT COUNT(*) FROM clientes"),
            "ativos": um("SELECT COUNT(*) FROM clientes WHERE ativo_ate >= ?", _agora().isoformat()),
            "receita_mes": um("SELECT COALESCE(SUM(valor),0) FROM pagamentos WHERE status='aprovado' "
                              "AND substr(criado_em,1,7)=?", mes),
            "videos_mes": um("SELECT COUNT(*) FROM trabalhos WHERE status='pronto' AND tipo='editar' "
                             "AND substr(concluido_em,1,7)=?", mes),
            "erros_7d": um("SELECT COUNT(*) FROM trabalhos WHERE status='erro' AND concluido_em >= ?",
                           (_agora() - timedelta(days=7)).isoformat()),
            "na_fila": um("SELECT COUNT(*) FROM trabalhos WHERE status IN ('fila','processando')"),
        }


def ultimos_trabalhos(n=30):
    with _lock, _con() as c:
        return [dict(r) for r in c.execute(
            "SELECT t.id, t.telefone, c.nome, t.tipo, t.status, t.erro, t.criado_em, t.concluido_em "
            "FROM trabalhos t LEFT JOIN clientes c USING(telefone) ORDER BY t.id DESC LIMIT ?", (n,))]


def ultimos_pagamentos(n=30):
    with _lock, _con() as c:
        return [dict(r) for r in c.execute(
            "SELECT p.*, c.nome FROM pagamentos p LEFT JOIN clientes c USING(telefone) "
            "ORDER BY p.criado_em DESC LIMIT ?", (n,))]


def backup(destino):
    """Cópia consistente do banco (pode rodar com o servidor ligado)."""
    with _lock, _con() as c:
        alvo = sqlite3.connect(destino)
        c.backup(alvo)
        alvo.close()


def ultima_mensagem(telefone):
    """Hora da última mensagem que o cliente mandou (para a janela de 24h do WhatsApp)."""
    with _lock, _con() as c:
        r = c.execute("SELECT MAX(criado_em) FROM mensagens WHERE telefone=?", (telefone,)).fetchone()[0]
    return datetime.fromisoformat(r) if r else None


def marcar_lembrete(telefone, chave):
    with _lock, _con() as c:
        c.execute("UPDATE clientes SET ultimo_lembrete=? WHERE telefone=?", (chave, telefone))


def vencidos_recentes(dias=2):
    lim = (_agora() - timedelta(days=dias)).isoformat()
    with _lock, _con() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM clientes WHERE ativo_ate BETWEEN ? AND ?", (lim, _agora().isoformat()))]


def apagar_cliente(telefone):
    """Exclusão a pedido (LGPD). Registros de pagamento ficam pelo prazo legal."""
    with _lock, _con() as c:
        pastas = [r[0] for r in c.execute("SELECT pasta FROM trabalhos WHERE telefone=? AND pasta IS NOT NULL",
                                          (telefone,))]
        existia = c.execute("DELETE FROM clientes WHERE telefone=?", (telefone,)).rowcount > 0
        c.execute("DELETE FROM trabalhos WHERE telefone=?", (telefone,))
        c.execute("DELETE FROM mensagens WHERE telefone=?", (telefone,))
    return existia, pastas


def inativos(dias=180):
    """Clientes sem assinatura ativa e sem mensagens há mais de `dias` dias."""
    lim = (_agora() - timedelta(days=dias)).isoformat()
    with _lock, _con() as c:
        return [r[0] for r in c.execute(
            "SELECT telefone FROM clientes c WHERE (ativo_ate IS NULL OR ativo_ate < ?) "
            "AND COALESCE((SELECT MAX(criado_em) FROM mensagens m WHERE m.telefone=c.telefone), c.criado_em) < ?",
            (_agora().isoformat(), lim))]
