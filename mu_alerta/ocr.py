# -*- coding: utf-8 -*-
"""Leitor de texto (OCR) que já vem no Windows 10/11, pelo pacote winocr."""
import asyncio
import logging
import threading

from .imagem import variantes_para_ocr
from .texto import achar_kills, kill_do_personagem, ler_numero_hp

log = logging.getLogger("mu_alerta")


class LeitorOCR:
    def __init__(self):
        self.idioma = None
        self.erro = None
        self._lock = threading.Lock()
        try:
            import winocr  # noqa: F401
            from PIL import Image
            self._winocr = winocr
            for lang in ("en-US", "en", "pt-BR", "pt"):
                try:
                    self._ler(Image.new("RGB", (80, 24), "white"), lang)
                    self.idioma = lang
                    break
                except Exception as e:  # idioma não instalado
                    self.erro = e
            if not self.idioma:
                self.erro = "o Windows não tem o leitor de texto (OCR) em inglês nem em português"
        except Exception as e:
            self.erro = e

    @property
    def ok(self):
        return self.idioma is not None

    def _ler(self, img, lang):
        r = self._winocr.recognize_pil(img, lang)
        if not hasattr(r, "lines"):
            # winocr novo devolve uma operação assíncrona do Windows (IAsyncOperation), não uma coroutine
            async def _esperar(op):
                return await op
            r = asyncio.run(_esperar(r))
        return [ln.text for ln in r.lines]

    def ler(self, img):
        if not self.ok:
            return []
        with self._lock:
            try:
                return self._ler(img.convert("RGB"), self.idioma)
            except Exception as e:
                log.warning("OCR falhou: %s", e)
                return []


def ler_frase_morte(quadro, cal, ocr, palavras, personagem=None):
    """Procura "X matou Y" na faixa de baixo. Devolve (matador ou None, linhas lidas)."""
    regiao = cal.get("frase_morte")
    if not regiao or not ocr or not ocr.ok:
        return None, []
    lidas = []
    for img in variantes_para_ocr(quadro.recorte(regiao)):
        linhas = ocr.ler(img)
        lidas.extend(linhas)
        matador = kill_do_personagem(achar_kills(linhas, palavras), personagem)
        if matador:
            return matador, linhas
    return None, lidas


def ler_hp_numero(quadro, cal, ocr):
    """(valor, máximo ou None) a partir do número do HP, ou None."""
    regiao = cal.get("hp_numero")
    if not regiao or not ocr or not ocr.ok:
        return None
    from PIL import Image, ImageChops
    img = quadro.recorte(regiao).convert("RGB")
    r, g, b = img.split()
    menor = ImageChops.darker(ImageChops.darker(r, g), b)
    so_branco = menor.point(lambda v: 0 if v >= 170 else 255)  # dígitos brancos -> preto
    so_branco = so_branco.resize((so_branco.width * 4, so_branco.height * 4), Image.LANCZOS)
    fundo = Image.new("L", (so_branco.width + 40, so_branco.height + 40), 255)
    fundo.paste(so_branco, (20, 20))
    return ler_numero_hp(ocr.ler(fundo))
