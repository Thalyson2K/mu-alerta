# -*- coding: utf-8 -*-
"""O vigia: olha cada janela, lê o HP, percebe a morte e espera a frase "X matou Y".
Não depende do Windows: recebe de fora as funções de janela, OCR e aviso."""
import datetime
import logging
import time

from .imagem import hp_orbe, interface_visivel
from .ocr import ler_frase_morte, ler_hp_numero
from .texto import mapa_do_titulo, personagem_do_titulo

log = logging.getLogger("mu_alerta")

VAZIO = 0.03      # abaixo disso a bola está vazia
VOLTOU = 0.10     # acima disso o personagem voltou


class Janela:
    def __init__(self, hwnd, numero, titulo):
        self.hwnd = hwnd
        self.numero = numero
        self.titulo = titulo
        self.personagem = personagem_do_titulo(titulo)
        self.fase = "vivo"            # vivo -> morrendo -> procurando -> morto -> vivo
        self.desde = 0.0
        self.hora_morte = None
        self.mapa = self.coords = None
        self.quadro_morte = None
        self.ultimo_ocr = 0.0
        self.ultima_varredura = 0.0
        self.hp = None
        self.hp_max = None
        self.ultimo_aviso_hp = 0.0
        self.sem_imagem = False
        self.interface = False
        self.ultimo_quadro = None

    @property
    def nome(self):
        return self.personagem or "janela #%d" % self.numero

    def resumo(self):
        mapa, coords = mapa_do_titulo(self.titulo)
        onde = ("%s (%s)" % (mapa, coords)) if mapa else "mapa ?"
        if self.sem_imagem:
            estado = "sem imagem (minimizada?)"
        elif self.fase in ("morrendo", "procurando", "morto"):
            estado = "MORTO"
        elif self.hp is None or not self.interface:
            estado = "HP ?"
        else:
            estado = "HP %d%%" % round(self.hp * 100)
        return "#%d %s - %s - %s" % (self.numero, self.nome, onde, estado)


class Monitor:
    """fontes precisa ter: listar() -> [(hwnd, titulo)], titulo(hwnd), capturar(hwnd) -> Quadro|None,
    existe(hwnd). avisos precisa ter: morte(evento), hp_baixo(janela, hp), fechou(janela), morte_local(janela)."""

    def __init__(self, cfg, cal, fontes, avisos, ocr=None, relogio=time.time, agora=datetime.datetime.now):
        self.cfg, self.cal = cfg, cal
        self.fontes, self.avisos, self.ocr = fontes, avisos, ocr
        self.relogio, self.agora = relogio, agora
        self.janelas = {}
        self.proximo_numero = 1
        self.ultima_lista = -1e9
        self.pausado = False

    # ---------- lista de janelas ----------
    def atualizar_lista(self, t):
        atuais = dict(self.fontes.listar())
        for hwnd, tit in atuais.items():
            if hwnd not in self.janelas:
                self.janelas[hwnd] = Janela(hwnd, self.proximo_numero, tit)
                self.proximo_numero += 1
                log.info("Vigiando %s", self.janelas[hwnd].nome)
        for hwnd in list(self.janelas):
            if hwnd not in atuais and not self.fontes.existe(hwnd):
                j = self.janelas.pop(hwnd)
                log.info("Janela fechou: %s", j.nome)
                if self.cfg.get("aviso_cliente_fechou") and j.personagem:
                    self.avisos.fechou(j)
        self.ultima_lista = t

    # ---------- leitura ----------
    def ler_hp(self, j, q):
        if self.cfg.get("modo_hp") == "numero" and self.cal.get("hp_numero"):
            lido = ler_hp_numero(q, self.cal, self.ocr)
            if lido is not None:
                valor, maximo = lido
                if maximo:
                    j.hp_max = maximo
                elif valor and (not j.hp_max or valor > j.hp_max):
                    j.hp_max = valor
                if valor == 0:
                    return 0.0
                if j.hp_max:
                    return min(1.0, valor / j.hp_max)
        return hp_orbe(q, self.cal)

    def _marcar_morte(self, j, t, q):
        j.desde = t
        j.hora_morte = self.agora()
        j.mapa, j.coords = mapa_do_titulo(j.titulo)
        j.quadro_morte = q

    def _finalizar(self, j, matador, quadro_frase=None):
        j.fase = "morto"
        j.desde = self.relogio()
        evento = {
            "personagem": j.nome, "numero": j.numero, "hwnd": j.hwnd,
            "hora": j.hora_morte, "mapa": j.mapa, "coords": j.coords,
            "matador": matador,
            "quadro": quadro_frase or j.quadro_morte,
            "quadro_morte": j.quadro_morte,
        }
        j.quadro_morte = None
        log.info("Morte: %s por %s em %s", j.nome, matador or "?", j.mapa or "?")
        self.avisos.morte(evento)

    def _procurar_frase(self, j, q, t):
        if t - j.ultimo_ocr < 0.4:
            return None
        j.ultimo_ocr = t
        matador, _ = ler_frase_morte(q, self.cal, self.ocr, self.cfg.get("palavras_morte") or ["matou"],
                                     j.personagem)
        return matador

    # ---------- uma volta ----------
    def passo(self):
        t = self.relogio()
        if t - self.ultima_lista >= 3:
            self.atualizar_lista(t)
        if self.pausado:
            return
        for j in list(self.janelas.values()):
            try:
                self._passo_janela(j, t)
            except Exception:
                log.exception("Erro vigiando %s", j.nome)

    def _passo_janela(self, j, t):
        cfg = self.cfg
        novo_titulo = self.fontes.titulo(j.hwnd)
        if novo_titulo:
            j.titulo = novo_titulo
            p = personagem_do_titulo(novo_titulo)
            if p and p != j.personagem:
                log.info("Janela #%d agora é %s", j.numero, p)
                j.personagem = p
                j.hp_max = None
        q = self.fontes.capturar(j.hwnd)
        j.sem_imagem = q is None
        if q is None:
            if j.fase == "procurando" and t - j.desde >= cfg["segundos_para_morte"] + cfg["espera_matador"]:
                self._finalizar(j, None)
            return
        j.ultimo_quadro = q
        j.interface = interface_visivel(q, self.cal)
        j.hp = self.ler_hp(j, q) if j.interface else None
        hp = j.hp

        if j.fase == "vivo":
            if j.interface and hp is not None and hp <= VAZIO:
                j.fase = "morrendo"
                self._marcar_morte(j, t, q)
            elif (cfg.get("aviso_hp_baixo") and j.interface and hp is not None
                  and hp < cfg.get("hp_baixo_porcento", 30) / 100.0
                  and t - j.ultimo_aviso_hp >= cfg.get("hp_baixo_intervalo", 60)):
                j.ultimo_aviso_hp = t
                self.avisos.hp_baixo(j, hp)
            elif (cfg.get("procurar_frase_sempre") and cfg.get("ler_matador")
                  and t - j.ultima_varredura >= 2):
                j.ultima_varredura = t
                matador = self._procurar_frase(j, q, t)
                if matador:  # o HP não acusou, mas a frase diz que ele morreu
                    self._marcar_morte(j, t, q)
                    self.avisos.morte_local(j)
                    self._finalizar(j, matador, q)

        elif j.fase == "morrendo":
            if not j.interface or (hp is not None and hp > VAZIO):
                j.fase = "vivo"          # foi só um piscar ou uma tela de carregamento
            elif t - j.desde >= cfg["segundos_para_morte"]:
                j.fase = "procurando"
                self.avisos.morte_local(j)
                if not (cfg.get("ler_matador") and self.ocr and self.ocr.ok):
                    self._finalizar(j, None)
                    return
                matador = self._procurar_frase(j, q, t)
                if matador:
                    self._finalizar(j, matador, q)

        elif j.fase == "procurando":
            matador = self._procurar_frase(j, q, t)
            if matador:
                self._finalizar(j, matador, q)
            elif t - j.desde >= cfg["segundos_para_morte"] + cfg["espera_matador"]:
                self._finalizar(j, None)

        elif j.fase == "morto":
            if j.interface and hp is not None and hp > VOLTOU:
                j.fase = "vivo"
                log.info("%s voltou", j.nome)
            elif hp is None and t - j.desde > 60:
                j.fase = "vivo"

    def status(self):
        if not self.janelas:
            return "Nenhuma janela do MU aberta."
        linhas = [j.resumo() for j in sorted(self.janelas.values(), key=lambda j: j.numero)]
        if self.pausado:
            linhas.insert(0, "(alerta pausado)")
        return "\n".join(linhas)

    def achar(self, texto):
        """Janela pelo número ou pelo nome do personagem."""
        texto = (texto or "").strip().lstrip("#")
        for j in self.janelas.values():
            if texto.isdigit() and j.numero == int(texto):
                return j
            if j.personagem and j.personagem.lower() == texto.lower():
                return j
        return None
