# -*- coding: utf-8 -*-
"""Entender o que o OCR leu: a frase "X matou Y", nomes parecidos e números de HP."""
import difflib
import re

_TROCAS = str.maketrans({"l": "i", "1": "i", "|": "i", "!": "i", "0": "o", "5": "s", "$": "s"})
_LIMPAR = " .,:;!|'\"`´()[]{}<>-_*"


def normalizar(nome):
    """Nome à prova dos erros comuns do OCR (I/l/1, O/0, maiúsculas)."""
    return nome.strip(_LIMPAR).lower().translate(_TROCAS)


def semelhanca(a, b):
    na, nb = normalizar(a), normalizar(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    return difflib.SequenceMatcher(None, na, nb).ratio()


def parecido(a, b, minimo=0.8):
    return semelhanca(a, b) >= minimo


def _e_palavra_de_morte(token, palavras):
    t = token.strip(_LIMPAR).lower().replace("rn", "m")
    return any(t == p or difflib.SequenceMatcher(None, t, p).ratio() >= 0.8 for p in palavras)


def achar_kills(linhas, palavras=("matou", "killed", "defeated")):
    """Lista de (matador, vítima) nas linhas lidas. Aceita "Fulano matou Ciclano"
    mesmo com o OCR trocando letras da palavra "matou"."""
    palavras = [p.lower() for p in palavras]
    kills = []
    for linha in linhas:
        toks = [t for t in re.split(r"\s+", linha.strip()) if t.strip(_LIMPAR)]
        for i in range(1, len(toks) - 1):
            if _e_palavra_de_morte(toks[i], palavras):
                matador = toks[i - 1].strip(_LIMPAR)
                vitima = toks[i + 1].strip(_LIMPAR)
                if len(matador) >= 2 and len(vitima) >= 2:
                    kills.append((matador, vitima))
    return kills


def kill_do_personagem(kills, personagem):
    """O matador do personagem, se a frase for sobre ele. Sem nome conhecido, aceita a primeira."""
    if not kills:
        return None
    if not personagem:
        return kills[0][0]
    melhor = max(kills, key=lambda k: semelhanca(k[1], personagem))
    return melhor[0] if semelhanca(melhor[1], personagem) >= 0.75 else None


def ler_numero_hp(linhas):
    """'1206' -> (1206, None); '1206/2022' -> (1206, 2022); nada -> None."""
    txt = " ".join(linhas).replace("O", "0").replace("o", "0").replace(" ", "")
    m = re.search(r"(\d{1,6})\s*/\s*(\d{1,6})", txt)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.search(r"\d{1,6}", txt)
    return (int(m.group(0)), None) if m else None


def personagem_do_titulo(titulo):
    """Título do Last MU: 'MU LAST PvP - [Valhalla - PvP 01] [KamiK] ... | Karutan (36,167)'"""
    partes = re.findall(r"\[([^\]]+)\]", titulo or "")
    if len(partes) >= 2 and " " not in partes[1].strip():
        return partes[1].strip()
    return None


def mapa_do_titulo(titulo):
    """('Karutan', '36,167') ou (None, None)."""
    m = re.search(r"\|\s*([^|(]+?)\s*\((\d+)\s*,\s*(\d+)\)", titulo or "")
    if not m:
        return None, None
    return m.group(1).strip(), "%s,%s" % (m.group(2), m.group(3))
