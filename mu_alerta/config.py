# -*- coding: utf-8 -*-
"""Configuração (config.json) e calibração (calibracao.json), guardadas na pasta do programa."""
import json
import os
import re
import sys

PADRAO = {
    # Clientes do jogo
    "processos": ["main.exe"],
    "titulo_contem": "",

    # Telegram (preencha no painel de configurações, nunca mande o token para ninguém)
    "telegram_token": "",
    "telegram_chat_id": "",
    "telegram_comandos": True,     # /status, /print, /pausar, /retomar pelo Telegram

    # Leitura do HP
    "intervalo": 0.5,              # segundos entre cada olhada nas janelas
    "modo_hp": "orbe",             # "orbe" (cor da bola de HP) ou "numero" (lê o número com OCR)
    "segundos_para_morte": 1.5,    # HP zerado por esse tempo = morreu

    # Quem matou
    "ler_matador": True,
    "espera_matador": 12,          # segundos procurando a frase "X matou Y" depois da morte
    "palavras_morte": ["matou", "killed", "defeated"],
    "procurar_frase_sempre": False,  # lê a faixa de baixo a cada 2 s mesmo sem o HP zerar (gasta mais CPU)

    # Outros avisos
    "aviso_hp_baixo": True,
    "hp_baixo_porcento": 30,
    "hp_baixo_intervalo": 60,      # no máximo 1 aviso de HP baixo por personagem a cada X segundos
    "aviso_cliente_fechou": True,
    "som": True,

    # Registro local
    "salvar_prints": True,
}

CALIB_PADRAO = {
    # Tudo em frações da área do jogo (0 a 1), então serve para qualquer tamanho de janela
    # com a mesma proporção. Mudou a resolução? Calibre de novo.
    "hp_topo": None,               # [x, y] perto do topo da bola de HP
    "hp_fundo": None,              # [x, y] perto do fundo da bola de HP
    "ui": None,                    # [x, y] num pedaço fixo da moldura
    "ui_cor": None,                # [r, g, b] dessa moldura
    "hp_numero": None,             # [x1, y1, x2, y2] em volta do número do HP (modo "numero")
    "frase_morte": [0.22, 0.70, 0.78, 0.95],  # faixa de baixo, centralizada, onde aparece "X matou Y"
}


def pasta_base():
    """Pasta do .exe (ou do main.py), onde ficam config, prints e log."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def caminho(nome):
    return os.path.join(pasta_base(), nome)


ARQ_CONFIG = "config.json"
ARQ_CALIB = "calibracao.json"


def _ler_json(arq):
    try:
        with open(arq, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _salvar_json(arq, dados):
    tmp = arq + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=2, ensure_ascii=False)
    os.replace(tmp, arq)


PASTA_EMBUTIDA = "amigos"  # só existe dentro do .exe da versão para amigos


def _embutido(nome, base=None):
    """Padrão que veio dentro do .exe (versão para amigos). Fora do .exe, ou sem o arquivo, devolve {}."""
    base = base or getattr(sys, "_MEIPASS", None)
    if not base:
        return {}
    lido = _ler_json(os.path.join(base, PASTA_EMBUTIDA, nome))
    return lido if isinstance(lido, dict) else {}


def carregar_config(arq=None, base_embutida=None):
    arq = arq or caminho(ARQ_CONFIG)
    cfg = dict(PADRAO)
    cfg.update({k: v for k, v in _embutido("padrao.json", base_embutida).items() if k in PADRAO})
    lido = _ler_json(arq)
    if isinstance(lido, dict):
        cfg.update({k: v for k, v in lido.items() if k in PADRAO})
    return cfg


def salvar_config(cfg, arq=None):
    _salvar_json(arq or caminho(ARQ_CONFIG), {k: cfg.get(k, v) for k, v in PADRAO.items()})


def carregar_calib(arq=None, base_embutida=None):
    arq = arq or caminho(ARQ_CALIB)
    cal = dict(CALIB_PADRAO)
    cal.update({k: v for k, v in _embutido("calibracao.json", base_embutida).items() if k in CALIB_PADRAO})
    lido = _ler_json(arq)
    if isinstance(lido, dict):
        cal.update({k: v for k, v in lido.items() if k in CALIB_PADRAO})
    return cal


def salvar_calib(cal, arq=None):
    _salvar_json(arq or caminho(ARQ_CALIB), cal)


def calib_pronta(cal):
    return bool(cal.get("hp_fundo") and cal.get("ui") and cal.get("ui_cor"))


# ---------- aproveitar o MU_ALERTA antigo (se estiver na mesma pasta) ----------

def importar_antigo(pasta, cfg, cal):
    """Copia token e chat do Telegram do mu_alerta_morte.py antigo, se existirem.
    A calibração antiga não é usada: o formato mudou e um ponto errado daria alarme falso.
    Devolve a lista do que foi aproveitado."""
    feito = []
    py = os.path.join(pasta, "mu_alerta_morte.py")
    if not cfg.get("telegram_token") and os.path.exists(py):
        try:
            with open(py, encoding="utf-8", errors="ignore") as f:
                texto = f.read()
            tok = re.search(r'^TELEGRAM_TOKEN\s*=\s*["\']([^"\']+)["\']', texto, re.M)
            chat = re.search(r'^TELEGRAM_CHAT_ID\s*=\s*["\']?([-\d]+)["\']?', texto, re.M)
            if tok:
                cfg["telegram_token"] = tok.group(1)
                feito.append("token do Telegram")
            if chat and not cfg.get("telegram_chat_id"):
                cfg["telegram_chat_id"] = chat.group(1)
                feito.append("chat do Telegram")
        except OSError:
            pass
    if not cfg.get("telegram_chat_id"):
        tj = _ler_json(os.path.join(pasta, "mu_telegram.json"))
        if isinstance(tj, dict) and tj.get("chat_id"):
            cfg["telegram_chat_id"] = str(tj["chat_id"])
            feito.append("chat do Telegram")
    return feito
