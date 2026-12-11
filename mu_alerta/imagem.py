# -*- coding: utf-8 -*-
"""Leitura da imagem capturada: cores, bola de HP, recortes. Não depende do Windows."""
import io


class Quadro:
    """Uma imagem da área do jogo: largura, altura e pixels BGRA (como o Windows entrega)."""
    __slots__ = ("w", "h", "px")

    def __init__(self, w, h, px):
        self.w, self.h, self.px = w, h, bytes(px)

    @classmethod
    def de_pil(cls, img):
        img = img.convert("RGBA")
        r, g, b, a = img.split()
        from PIL import Image
        bgra = Image.merge("RGBA", (b, g, r, a))
        return cls(img.width, img.height, bgra.tobytes())

    def pil(self):
        from PIL import Image
        return Image.frombuffer("RGBA", (self.w, self.h), self.px, "raw", "BGRA", 0, 1).convert("RGB")

    def png(self):
        buf = io.BytesIO()
        self.pil().save(buf, "PNG", optimize=False, compress_level=6)
        return buf.getvalue()

    def jpg(self, qualidade=88):
        buf = io.BytesIO()
        self.pil().save(buf, "JPEG", quality=qualidade)
        return buf.getvalue()

    def ponto(self, fx, fy):
        return fx * self.w, fy * self.h

    def recorte(self, ret):
        """ret = [x1, y1, x2, y2] em frações -> imagem PIL."""
        x1, y1, x2, y2 = ret
        caixa = (int(x1 * self.w), int(y1 * self.h), max(int(x2 * self.w), int(x1 * self.w) + 1),
                 max(int(y2 * self.h), int(y1 * self.h) + 1))
        return self.pil().crop(caixa)


def amostra(q, x, y, r=2):
    """Cor média (R, G, B) de um quadradinho em volta de (x, y) em pixels."""
    x, y = int(round(x)), int(round(y))
    sr = sg = sb = n = 0
    px, w = q.px, q.w
    for yy in range(max(0, y - r), min(q.h, y + r + 1)):
        base = yy * w
        for xx in range(max(0, x - r), min(w, x + r + 1)):
            i = (base + xx) * 4
            sb += px[i]
            sg += px[i + 1]
            sr += px[i + 2]
            n += 1
    if not n:
        return None
    return (sr // n, sg // n, sb // n)


def cor_viva(c):
    """Bola de HP com vida: cor forte (vermelha, ou verde quando envenenado)."""
    if c is None:
        return False
    return max(c) >= 70 and (max(c) - min(c)) >= 50


def cor_branca(c):
    """Pixel de texto branco por cima da bola (o número do HP): não conta nem como cheio nem vazio."""
    return c is not None and min(c) >= 170 and (max(c) - min(c)) < 45


def cor_parecida(a, b, tol=40):
    return a is not None and b is not None and max(abs(a[i] - b[i]) for i in range(3)) <= tol


def interface_visivel(q, cal, tol=40):
    if not cal.get("ui") or not cal.get("ui_cor"):
        return True
    return cor_parecida(amostra(q, *q.ponto(*cal["ui"])), tuple(cal["ui_cor"]), tol)


def hp_orbe(q, cal, amostras=24):
    """Quanto da bola de HP está cheio, de 0 a 1.
    Com topo e fundo calibrados, mede a altura do líquido. Só com o fundo, diz 1 (tem vida) ou 0."""
    fundo = cal.get("hp_fundo")
    if not fundo:
        return None
    topo = cal.get("hp_topo")
    if not topo:
        return 1.0 if cor_viva(amostra(q, *q.ponto(*fundo))) else 0.0
    (xt, yt), (xf, yf) = q.ponto(*topo), q.ponto(*fundo)
    cheios = validos = 0
    for k in range(amostras):
        t = k / (amostras - 1)
        c = amostra(q, xf + (xt - xf) * t, yf + (yt - yf) * t, 1)
        if cor_branca(c):
            continue
        validos += 1
        if cor_viva(c):
            cheios += 1
    if not validos:
        return None
    return cheios / validos


def mascara_texto_claro(img, limiar=150):
    """Deixa só as letras claras/coloridas (texto do jogo) em preto sobre branco, para o OCR."""
    from PIL import ImageChops
    r, g, b = img.convert("RGB").split()
    maior = ImageChops.lighter(ImageChops.lighter(r, g), b)
    return maior.point(lambda v: 0 if v >= limiar else 255)


def variantes_para_ocr(img, escala=3):
    """Versões da mesma faixa para tentar o OCR, da mais rápida para a mais trabalhada."""
    from PIL import Image, ImageOps
    grande = img.convert("RGB").resize((img.width * escala, img.height * escala), Image.LANCZOS)
    yield grande
    yield ImageOps.autocontrast(ImageOps.grayscale(grande))
    yield mascara_texto_claro(grande, 150)
    yield mascara_texto_claro(grande, 200)
