# -*- coding: utf-8 -*-
"""Testes da parte que não depende do Windows: leitura do HP, frase de morte e a vigia."""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw  # noqa: E402

from mu_alerta import config  # noqa: E402
from mu_alerta.imagem import Quadro, hp_orbe, interface_visivel, mascara_texto_claro  # noqa: E402
from mu_alerta.monitor import Monitor  # noqa: E402
from mu_alerta.texto import (achar_kills, kill_do_personagem, ler_numero_hp,  # noqa: E402
                             mapa_do_titulo, personagem_do_titulo)

W, H = 800, 600
ORBE = (100, 520, 45)  # centro x, y e raio
UI = (30, 590)
TITULO = "MU LAST PvP - [Valhalla - PvP 01] [Kamila] Lv 400 | Karutan (36,167)"
CAL = dict(config.CALIB_PADRAO, hp_topo=[100 / W, (520 - 38) / H], hp_fundo=[100 / W, (520 + 38) / H],
           ui=[UI[0] / W, UI[1] / H], ui_cor=[90, 90, 100])


def tela(hp=1.0, texto=None, interface=True):
    img = Image.new("RGB", (W, H), (40, 60, 40))
    d = ImageDraw.Draw(img)
    if interface:
        d.rectangle([0, 470, W, H], fill=(90, 90, 100))
    cx, cy, r = ORBE
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(25, 20, 20))
    if hp > 0:
        topo = cy + r - 2 * r * hp
        cheio = Image.new("L", (W, H), 0)
        ImageDraw.Draw(cheio).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
        ImageDraw.Draw(cheio).rectangle([0, 0, W, topo], fill=0)
        img.paste((200, 20, 20), mask=cheio)
    d.text((cx - 12, cy - 5), "1206", fill=(255, 255, 255))
    if texto:
        d.text((300, 500), texto, fill=(255, 230, 120))
    return Quadro.de_pil(img)


# ---------------- texto ----------------

def test_frase_matou():
    assert achar_kills(["XXCRAZYXX matou Kamila"]) == [("XXCRAZYXX", "Kamila")]


def test_frase_com_erros_de_ocr():
    assert achar_kills(["XXCRAZYXX rnatou Kamila."]) == [("XXCRAZYXX", "Kamila")]
    assert achar_kills(["XXCRAZYXX mat0u KamiIa"])[0][0] == "XXCRAZYXX"
    assert achar_kills(["nada a ver aqui"]) == []


def test_matador_do_personagem_certo():
    kills = achar_kills(["Fulano matou Outro", "XXCRAZYXX matou KamiIa"])
    assert kill_do_personagem(kills, "Kamila") == "XXCRAZYXX"
    assert kill_do_personagem(kills, "DLordK") is None
    assert kill_do_personagem(kills, None) == "Fulano"


def test_titulo():
    assert personagem_do_titulo(TITULO) == "Kamila"
    assert mapa_do_titulo(TITULO) == ("Karutan", "36,167")
    assert mapa_do_titulo("MU") == (None, None)


def test_numero_hp():
    assert ler_numero_hp(["1206"]) == (1206, None)
    assert ler_numero_hp(["HP 1206 / 2022"]) == (1206, 2022)
    assert ler_numero_hp(["O"]) == (0, None)
    assert ler_numero_hp([""]) is None


# ---------------- imagem ----------------

def test_orbe_cheio_meio_vazio():
    assert hp_orbe(tela(1.0), CAL) > 0.9
    assert 0.35 < hp_orbe(tela(0.5), CAL) < 0.65
    assert hp_orbe(tela(0.0), CAL) <= 0.03


def test_orbe_so_com_fundo_calibrado():
    cal = dict(CAL, hp_topo=None)
    assert hp_orbe(tela(0.6), cal) == 1.0
    assert hp_orbe(tela(0.0), cal) == 0.0


def test_interface():
    assert interface_visivel(tela(), CAL)
    assert not interface_visivel(tela(interface=False), CAL)


def test_mascara_texto():
    m = mascara_texto_claro(tela(texto="XX matou Y").recorte([0.3, 0.8, 0.8, 0.9]))
    assert m.getextrema() == (0, 255)


# ---------------- a vigia ----------------

class Fontes:
    def __init__(self):
        self.q = tela()
        self.abertas = {1: TITULO}

    def listar(self):
        return list(self.abertas.items())

    def titulo(self, hwnd):
        return self.abertas.get(hwnd, "")

    def capturar(self, hwnd):
        return self.q if hwnd in self.abertas else None

    def existe(self, hwnd):
        return hwnd in self.abertas


class OCRFalso:
    """Finge o OCR: devolve a frase só quando ela está "na tela" (marcada no quadro)."""
    ok = True

    def __init__(self):
        self.frase = None

    def ler(self, img):
        return [self.frase] if self.frase else []


class Avisos:
    def __init__(self):
        self.mortes, self.baixos, self.fechados, self.locais = [], [], [], []

    def morte(self, ev):
        self.mortes.append(ev)

    def hp_baixo(self, j, hp):
        self.baixos.append(hp)

    def fechou(self, j):
        self.fechados.append(j.nome)

    def morte_local(self, j):
        self.locais.append(j.nome)


class Relogio:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def montar(**cfg_extra):
    cfg = dict(config.PADRAO, **cfg_extra)
    f, o, a, r = Fontes(), OCRFalso(), Avisos(), Relogio()
    m = Monitor(cfg, CAL, f, a, o, relogio=r, agora=lambda: datetime.datetime(2026, 12, 11, 8, 15, 32))
    return m, f, o, a, r


def andar(m, r, segundos, passo=0.5):
    fim = r.t + segundos
    while r.t < fim:
        m.passo()
        r.t += passo


def test_morte_com_matador_que_aparece_depois():
    m, f, o, a, r = montar()
    andar(m, r, 2)
    f.q = tela(0.0)
    andar(m, r, 4)                      # morreu, frase ainda não apareceu
    assert a.locais == ["Kamila"] and a.mortes == []
    o.frase = "XXCRAZYXX matou Kamila"  # apareceu alguns segundos depois
    f.q = tela(0.0, texto="XXCRAZYXX matou Kamila")
    andar(m, r, 1)
    assert len(a.mortes) == 1
    ev = a.mortes[0]
    assert ev["matador"] == "XXCRAZYXX"
    assert ev["mapa"] == "Karutan" and ev["coords"] == "36,167"
    assert ev["hora"].strftime("%H:%M:%S") == "08:15:32"
    assert ev["quadro"] is f.q          # o print é o da frase na tela


def test_morte_sem_frase_manda_mesmo_assim():
    m, f, o, a, r = montar(espera_matador=5)
    andar(m, r, 1)
    f.q = tela(0.0)
    andar(m, r, 8)
    assert len(a.mortes) == 1 and a.mortes[0]["matador"] is None


def test_frase_de_outro_personagem_nao_conta():
    m, f, o, a, r = montar(espera_matador=4)
    andar(m, r, 1)
    f.q = tela(0.0)
    o.frase = "XXCRAZYXX matou DLordK"
    andar(m, r, 7)
    assert len(a.mortes) == 1 and a.mortes[0]["matador"] is None


def test_piscada_de_hp_nao_e_morte():
    m, f, o, a, r = montar()
    andar(m, r, 1)
    f.q = tela(0.0)
    andar(m, r, 0.5)
    f.q = tela(0.8)
    andar(m, r, 5)
    assert a.mortes == [] and a.locais == []


def test_tela_de_carregamento_nao_e_morte():
    m, f, o, a, r = montar()
    f.q = tela(0.0, interface=False)
    andar(m, r, 10)
    assert a.mortes == []


def test_um_aviso_por_morte_e_volta():
    m, f, o, a, r = montar(espera_matador=2)
    andar(m, r, 1)
    f.q = tela(0.0)
    andar(m, r, 10)
    f.q = tela(1.0)
    andar(m, r, 2)
    assert m.janelas[1].fase == "vivo"
    f.q = tela(0.0)
    andar(m, r, 10)
    assert len(a.mortes) == 2


def test_hp_baixo_com_intervalo():
    m, f, o, a, r = montar(hp_baixo_porcento=30, hp_baixo_intervalo=60)
    f.q = tela(0.2)
    andar(m, r, 30)
    assert len(a.baixos) == 1


def test_cliente_fechou():
    m, f, o, a, r = montar()
    andar(m, r, 1)
    del f.abertas[1]
    andar(m, r, 4)
    assert a.fechados == ["Kamila"]


def test_status():
    m, f, o, a, r = montar()
    andar(m, r, 1)
    assert "Kamila - Karutan (36,167) - HP" in m.status()
    assert m.achar("1") is m.achar("kamila")


def test_importar_antigo(tmp_path):
    (tmp_path / "mu_alerta_morte.py").write_text('TELEGRAM_TOKEN = "123:abc"\nTELEGRAM_CHAT_ID = "999"\n')
    (tmp_path / "mu_calibracao.json").write_text(
        '{"largura": 1000, "altura": 800, "hp": [100, 700], "ui": [50, 780], "ui_cor": [1, 2, 3]}')
    cfg, cal = dict(config.PADRAO), dict(config.CALIB_PADRAO)
    feito = config.importar_antigo(str(tmp_path), cfg, cal)
    assert cfg["telegram_token"] == "123:abc" and cfg["telegram_chat_id"] == "999"
    assert not config.calib_pronta(cal)   # calibração antiga não é aproveitada
    assert len(feito) == 2


def test_legenda():
    from mu_alerta.alertas import legenda_morte
    ev = {"personagem": "Kamila", "matador": "XXCRAZYXX", "numero": 2, "mapa": "Karutan", "coords": "36,167",
          "hora": datetime.datetime(2026, 12, 11, 8, 15, 32)}
    txt = legenda_morte(ev)
    assert "Quem matou: XXCRAZYXX" in txt and "11/12/2026 08:15:32" in txt and "Karutan (36,167)" in txt


def test_padrao_embutido_da_versao_amigos(tmp_path):
    emb = tmp_path / "exe" / config.PASTA_EMBUTIDA
    emb.mkdir(parents=True)
    (emb / "padrao.json").write_text('{"telegram_token": "123:abc", "telegram_chat_id": "", '
                                     '"telegram_comandos": false, "chave_estranha": 1}')
    (emb / "calibracao.json").write_text('{"hp_fundo": [0.1, 0.9], "ui": [0.5, 0.95], "ui_cor": [10, 20, 30]}')
    base = str(tmp_path / "exe")
    arq = str(tmp_path / "config.json")

    cfg = config.carregar_config(arq, base_embutida=base)
    assert cfg["telegram_token"] == "123:abc" and cfg["telegram_chat_id"] == ""
    assert cfg["telegram_comandos"] is False and "chave_estranha" not in cfg
    assert config.calib_pronta(config.carregar_calib(str(tmp_path / "calib.json"), base_embutida=base))

    # o config.json do PC do amigo vale mais que o padrão embutido
    (tmp_path / "config.json").write_text('{"telegram_chat_id": "555"}')
    cfg = config.carregar_config(arq, base_embutida=base)
    assert cfg["telegram_chat_id"] == "555" and cfg["telegram_token"] == "123:abc"

    # fora do .exe dos amigos nada muda
    assert config.carregar_config(str(tmp_path / "nada.json"))["telegram_token"] == ""


def test_bot_responde_id_para_outro_chat():
    import threading
    import urllib.parse
    from mu_alerta.telegram import Telegram

    def msg(uid, chat, texto):
        return {"update_id": uid, "message": {"chat": {"id": chat}, "text": texto}}

    lotes = [{"result": []},
             {"result": [msg(1, 777, "oi"), msg(2, 777, "oi de novo"), msg(3, 111, "/status")]}]
    enviados, comandos = [], []
    parar = threading.Event()
    t = Telegram("123:abc", "111")

    def falso(metodo, dados=None, timeout=30, cabecalhos=None):
        if metodo == "sendMessage":
            enviados.append(dict(urllib.parse.parse_qsl(dados.decode())))
            return {"ok": True}
        if not lotes:
            parar.set()
            return {"result": []}
        return lotes.pop(0)

    t._chamar = falso
    t.ouvir_comandos(lambda c, a: comandos.append(c), parar)
    import time
    time.sleep(0.2)  # o comando roda numa thread
    assert len(enviados) == 1 and enviados[0]["chat_id"] == "777" and "777" in enviados[0]["text"]
    assert comandos == ["status"]   # mensagem do outro chat não vira comando


def test_mensagem_ligado():
    from mu_alerta.app import mensagem_ligado
    assert "/ajuda" in mensagem_ligado({"telegram_comandos": True})
    assert "/ajuda" not in mensagem_ligado({"telegram_comandos": False})
