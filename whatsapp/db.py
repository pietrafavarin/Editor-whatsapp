"""Banco de dados SQLite: clientes, pagamentos e vídeos processados."""
import os
import sqlite3
import threading
from datetime import datetime, timedelta

from . import config
from .planos import PLANOS, TESTE_GRATIS_VIDEOS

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
            mes_ref TEXT,              -- 'AAAA-MM' do contador abaixo
            videos_mes INTEGER DEFAULT 0,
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
        CREATE TABLE IF NOT EXISTS mensagens (
            id TEXT PRIMARY KEY,       -- id da mensagem do WhatsApp (evita processar 2x)
            telefone TEXT,
            criado_em TEXT
        );
        """)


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
    mes = _agora().strftime("%Y-%m")
    usados = cl["videos_mes"] if cl["mes_ref"] == mes else 0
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
    mes = _agora().strftime("%Y-%m")
    with _lock, _con() as c:
        if sit["motivo"] == "teste":
            c.execute("UPDATE clientes SET videos_gratis_usados = videos_gratis_usados + 1 WHERE telefone=?",
                      (telefone,))
            return
        r = c.execute("SELECT mes_ref, videos_mes, extras, plano FROM clientes WHERE telefone=?",
                      (telefone,)).fetchone()
        usados = r["videos_mes"] if r["mes_ref"] == mes else 0
        limite = PLANOS[r["plano"]]["videos_mes"]
        if usados >= limite and r["extras"] > 0:
            c.execute("UPDATE clientes SET extras = extras - 1 WHERE telefone=?", (telefone,))
        else:
            c.execute("UPDATE clientes SET mes_ref=?, videos_mes=? WHERE telefone=?",
                      (mes, usados + 1, telefone))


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
        c.execute("UPDATE clientes SET plano=?, ativo_ate=? WHERE telefone=?", (plano, fim.isoformat(), telefone))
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
