# -*- coding: utf-8 -*-
"""O programa da bandeja: vigia em segundo plano, comandos do Telegram e menu perto do relógio."""
import logging
import logging.handlers
import os
import subprocess
import sys
import threading
import time

from . import VERSAO, config

log = logging.getLogger("mu_alerta")

AJUDA = ("Comandos do MU Alerta:\n"
         "/status - HP e mapa de cada personagem\n"
         "/print - print de todas as janelas\n"
         "/print KamiK (ou /print 2) - print de uma janela\n"
         "/pausar e /retomar - para e volta a vigiar")


def configurar_log():
    log.setLevel(logging.INFO)
    h = logging.handlers.RotatingFileHandler(config.caminho("mu_alerta.log"), maxBytes=1_000_000,
                                             backupCount=2, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%d/%m %H:%M:%S"))
    log.addHandler(h)


def comando_proprio(*args):
    """Como abrir este mesmo programa com outro modo (calibrar, config, testar)."""
    if getattr(sys, "frozen", False):
        return [sys.executable, *args]
    main = os.path.join(config.pasta_base(), "main.py")
    exe = sys.executable
    if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
        exe = exe[:-10] + "pythonw.exe"
    return [exe, main, *args]


def abrir_tela(modo, esperar=False):
    p = subprocess.Popen(comando_proprio(modo), cwd=config.pasta_base())
    if esperar:
        p.wait()


# ---------- iniciar com o Windows (só para o seu usuário) ----------
CHAVE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
NOME_RUN = "MU Alerta"


def inicia_com_windows():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN) as k:
            winreg.QueryValueEx(k, NOME_RUN)
            return True
    except OSError:
        return False


def alternar_inicio_windows():
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN, 0, winreg.KEY_SET_VALUE) as k:
        if inicia_com_windows():
            winreg.DeleteValue(k, NOME_RUN)
        else:
            winreg.SetValueEx(k, NOME_RUN, 0, winreg.REG_SZ,
                              " ".join('"%s"' % p for p in comando_proprio()))


def icone_imagem(cor=(200, 30, 30)):
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([2, 2, 62, 62], fill=cor + (255,), outline=(255, 215, 80, 255), width=4)
    d.ellipse([16, 18, 28, 32], fill=(255, 255, 255, 255))
    d.ellipse([36, 18, 48, 32], fill=(255, 255, 255, 255))
    d.rectangle([24, 40, 40, 50], fill=(255, 255, 255, 255))
    return img


class Fontes:
    def __init__(self, janelas, cfg):
        self.j, self.cfg = janelas, cfg

    def listar(self):
        return self.j.janelas_mu(self.cfg)

    def titulo(self, hwnd):
        return self.j.titulo(hwnd)

    def capturar(self, hwnd):
        return self.j.capturar(hwnd)

    def existe(self, hwnd):
        return self.j.existe(hwnd)


class App:
    def __init__(self):
        from . import janelas
        from .alertas import Avisos
        from .monitor import Monitor
        from .ocr import LeitorOCR
        from .telegram import Telegram

        self.janelas = janelas
        self.parar = threading.Event()
        self.cfg = config.carregar_config()
        self.cal = config.carregar_calib()

        feito = config.importar_antigo(config.pasta_base(), self.cfg, self.cal)
        if feito:
            config.salvar_config(self.cfg)
            config.salvar_calib(self.cal)
            log.info("Aproveitado do MU_ALERTA antigo: %s", ", ".join(feito))
        if not self.cfg["telegram_token"] or not self.cfg["telegram_chat_id"]:
            abrir_tela("config", esperar=True)
            self.cfg = config.carregar_config()
        if not config.calib_pronta(self.cal):
            abrir_tela("calibrar", esperar=True)
            self.cal = config.carregar_calib()

        self.ocr = LeitorOCR()
        if not self.ocr.ok:
            log.warning("Leitor de texto indisponível (%s): os avisos vão sem o nome de quem matou.", self.ocr.erro)
        self.telegram = Telegram(self.cfg["telegram_token"], self.cfg["telegram_chat_id"])
        self.avisos = Avisos(self.cfg, self.telegram, janelas)
        self.monitor = Monitor(self.cfg, self.cal, Fontes(janelas, self.cfg), self.avisos, self.ocr)
        self._mtimes = self._ler_mtimes()
        self.icone = None

    # ---------- recarregar quando o painel ou a calibração salvarem ----------
    def _ler_mtimes(self):
        res = []
        for nome in (config.ARQ_CONFIG, config.ARQ_CALIB):
            try:
                res.append(os.path.getmtime(config.caminho(nome)))
            except OSError:
                res.append(None)
        return res

    def _recarregar_se_mudou(self):
        m = self._ler_mtimes()
        if m == self._mtimes:
            return
        self._mtimes = m
        self.cfg.clear()
        self.cfg.update(config.carregar_config())
        self.cal.clear()
        self.cal.update(config.carregar_calib())
        self.telegram.token = self.cfg["telegram_token"]
        self.telegram.chat_id = str(self.cfg["telegram_chat_id"])
        log.info("Configurações recarregadas")

    def vigiar(self):
        ultima = 0
        while not self.parar.is_set():
            inicio = time.time()
            if inicio - ultima > 2:
                self._recarregar_se_mudou()
                ultima = inicio
            mortos_antes = sum(1 for j in self.monitor.janelas.values() if j.fase == "morto")
            self.monitor.passo()
            mortos = [j for j in self.monitor.janelas.values() if j.fase == "morto"]
            if self.icone and len(mortos) > mortos_antes:
                try:
                    self.icone.notify("%s morreu" % mortos[-1].nome, "MU Alerta")
                except Exception:
                    pass
            self.parar.wait(max(0.05, float(self.cfg.get("intervalo", 0.5)) - (time.time() - inicio)))

    # ---------- comandos do Telegram ----------
    def comando(self, cmd, arg):
        t = self.telegram
        if cmd in ("start", "ajuda", "help"):
            t.texto(AJUDA)
        elif cmd == "status":
            t.texto(self.monitor.status())
        elif cmd == "print":
            alvos = list(self.monitor.janelas.values())
            if arg:
                j = self.monitor.achar(arg)
                if not j:
                    t.texto("Não achei a janela \"%s\". Mande /status para ver os nomes." % arg)
                    return
                alvos = [j]
            if not alvos:
                t.texto("Nenhuma janela do MU aberta.")
            for j in sorted(alvos, key=lambda j: j.numero):
                q = self.janelas.capturar(j.hwnd)
                if q:
                    t.foto(q.jpg(), j.resumo(), tentativas=1)
                else:
                    t.texto("%s: sem imagem (minimizada?)" % j.resumo())
        elif cmd == "pausar":
            self.monitor.pausado = True
            t.texto("⏸️ Alerta pausado. Mande /retomar para voltar.")
        elif cmd == "retomar":
            self.monitor.pausado = False
            t.texto("▶️ Vigiando de novo.")
        else:
            t.texto(AJUDA)

    def ouvir(self):
        while not self.parar.is_set():
            if self.cfg.get("telegram_comandos") and self.telegram.ok:
                self.telegram.ouvir_comandos(self.comando, self.parar)
            self.parar.wait(15)

    # ---------- bandeja ----------
    def rodar(self):
        import pystray
        from pystray import Menu, MenuItem as Item

        def pausar(_i, _it):
            self.monitor.pausado = not self.monitor.pausado

        def status(_i, _it):
            self.janelas.mensagem(self.monitor.status(), "MU Alerta %s" % VERSAO)

        def abrir_pasta(_i, _it):
            os.makedirs(config.caminho("mortes"), exist_ok=True)
            os.startfile(config.caminho("mortes"))

        def sair(icone, _it):
            self.parar.set()
            icone.stop()

        menu = Menu(
            Item("Ver status", status, default=True),
            Item("Pausar", pausar, checked=lambda _i: self.monitor.pausado),
            Menu.SEPARATOR,
            Item("Configurações...", lambda *_: abrir_tela("config")),
            Item("Calibrar...", lambda *_: abrir_tela("calibrar")),
            Item("Teste ao vivo...", lambda *_: abrir_tela("testar")),
            Item("Abrir pasta de prints", abrir_pasta),
            Item("Abrir relatório", lambda *_: os.startfile(config.caminho("relatorio_mortes.csv"))
                 if os.path.exists(config.caminho("relatorio_mortes.csv")) else None),
            Item("Iniciar com o Windows", lambda *_: alternar_inicio_windows(),
                 checked=lambda _i: inicia_com_windows()),
            Menu.SEPARATOR,
            Item("Sair", sair),
        )
        self.icone = pystray.Icon("mu_alerta", icone_imagem(), "MU Alerta - vigiando", menu)
        threading.Thread(target=self.vigiar, daemon=True).start()
        threading.Thread(target=self.ouvir, daemon=True).start()
        log.info("MU Alerta %s iniciado (OCR: %s)", VERSAO, self.ocr.idioma or "indisponível")
        if self.telegram.ok:
            threading.Thread(target=self.telegram.texto, daemon=True,
                             args=(mensagem_ligado(self.cfg),)).start()
        self.icone.run()


def mensagem_ligado(cfg):
    """Com os comandos desligados (versão para amigos), não manda usar /ajuda."""
    if cfg.get("telegram_comandos"):
        return "🟢 MU Alerta ligado. Mande /ajuda para ver os comandos."
    return "🟢 MU Alerta ligado. Os avisos vão chegar aqui."


def principal():
    configurar_log()
    from . import janelas
    if not janelas.instancia_unica():
        janelas.mensagem("O MU Alerta já está aberto. Procure o ícone perto do relógio.")
        return
    try:
        App().rodar()
    except Exception:
        log.exception("Erro fatal")
        janelas.mensagem("O MU Alerta parou por um erro. Veja o arquivo mu_alerta.log na pasta do programa.")
