# -*- coding: utf-8 -*-
"""O que acontece quando alguém morre: som, janela piscando, print salvo, relatório e Telegram."""
import logging
import math
import os
import queue
import struct
import threading
import wave

from . import config

log = logging.getLogger("mu_alerta")


def legenda_morte(ev):
    linhas = ["☠️ %s morreu" % ev["personagem"]]
    if ev.get("matador"):
        linhas.append("🗡️ Quem matou: %s" % ev["matador"])
    else:
        linhas.append("🗡️ Quem matou: não apareceu na tela (monstro?)")
    if ev.get("hora"):
        linhas.append("🕒 %s" % ev["hora"].strftime("%d/%m/%Y %H:%M:%S"))
    if ev.get("mapa"):
        linhas.append("🗺️ %s%s" % (ev["mapa"], " (%s)" % ev["coords"] if ev.get("coords") else ""))
    else:
        linhas.append("🗺️ mapa não identificado")
    linhas.append("🪟 Janela #%d" % ev["numero"])
    return "\n".join(linhas)


def gerar_som(arq):
    """Cria um som curto de alerta (morte.wav) se não houver nenhum."""
    taxa = 22050
    notas = [(880, 0.18), (660, 0.18), (440, 0.35)]
    amostras = bytearray()
    for freq, dur in notas:
        n = int(taxa * dur)
        for i in range(n):
            env = min(1.0, i / 300, (n - i) / 600)
            amostras += struct.pack("<h", int(12000 * env * math.sin(2 * math.pi * freq * i / taxa)))
    with wave.open(arq, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taxa)
        w.writeframes(bytes(amostras))


class Avisos:
    def __init__(self, cfg, telegram, janelas_mod=None):
        self.cfg = cfg
        self.telegram = telegram
        self.win = janelas_mod
        self.fila = queue.Queue()
        threading.Thread(target=self._enviar_em_ordem, daemon=True).start()

    # ----- envio em segundo plano, um de cada vez, sem travar a vigia -----
    def _enviar_em_ordem(self):
        while True:
            tarefa = self.fila.get()
            try:
                tarefa()
            except Exception:
                log.exception("Falha ao enviar aviso")

    def _som(self):
        if not self.cfg.get("som"):
            return
        try:
            import winsound
            arq = config.caminho("morte.wav")
            if not os.path.exists(arq):
                gerar_som(arq)
            winsound.PlaySound(arq, winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception as e:
            log.debug("som: %s", e)

    # ----- chamados pelo Monitor -----
    def morte_local(self, j):
        """Na hora em que a morte é confirmada: som e janela piscando (o Telegram vem depois)."""
        self._som()
        if self.win:
            try:
                self.win.piscar(j.hwnd)
            except Exception:
                pass

    def morte(self, ev):
        legenda = legenda_morte(ev)
        self.fila.put(lambda: self._registrar_e_enviar(ev, legenda))

    def _registrar_e_enviar(self, ev, legenda):
        quadro = ev.get("quadro")
        arquivo = ""
        if quadro and self.cfg.get("salvar_prints"):
            try:
                pasta = config.caminho("mortes")
                os.makedirs(pasta, exist_ok=True)
                base = "%s_%s" % (ev["hora"].strftime("%Y-%m-%d_%H-%M-%S"),
                                  "".join(c for c in ev["personagem"] if c.isalnum()) or "janela")
                arquivo = os.path.join(pasta, base + ".png")
                with open(arquivo, "wb") as f:
                    f.write(quadro.png())
            except Exception as e:
                log.warning("Não consegui salvar o print: %s", e)
        self._relatorio(ev, arquivo)
        if self.telegram and self.telegram.ok:
            if quadro:
                self.telegram.foto(quadro.jpg(), legenda)
            else:
                self.telegram.texto(legenda)

    def _relatorio(self, ev, arquivo):
        arq = config.caminho("relatorio_mortes.csv")
        novo = not os.path.exists(arq)
        try:
            with open(arq, "a", encoding="utf-8-sig") as f:
                if novo:
                    f.write("data;hora;personagem;matador;mapa;coordenadas;janela;print\n")
                h = ev["hora"]
                campos = [h.strftime("%d/%m/%Y"), h.strftime("%H:%M:%S"), ev["personagem"],
                          ev.get("matador") or "", ev.get("mapa") or "", ev.get("coords") or "",
                          str(ev["numero"]), arquivo]
                f.write(";".join(c.replace(";", ",") for c in campos) + "\n")
        except Exception as e:
            log.warning("Não consegui gravar o relatório: %s", e)

    def hp_baixo(self, j, hp):
        from .texto import mapa_do_titulo
        mapa, coords = mapa_do_titulo(j.titulo)
        msg = "⚠️ %s com HP baixo: %d%%%s" % (j.nome, round(hp * 100),
                                             " em %s (%s)" % (mapa, coords) if mapa else "")
        log.info(msg)
        if self.telegram and self.telegram.ok:
            self.fila.put(lambda: self.telegram.texto(msg))

    def fechou(self, j):
        msg = "🔌 O cliente de %s fechou ou caiu (janela #%d)." % (j.nome, j.numero)
        log.info(msg)
        if self.telegram and self.telegram.ok:
            self.fila.put(lambda: self.telegram.texto(msg))
