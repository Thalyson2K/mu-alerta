# -*- coding: utf-8 -*-
"""MU Alerta 2.

  main.py             -> abre o alerta (ícone perto do relógio)
  main.py calibrar    -> marca a bola de HP, a moldura e a faixa da frase "X matou Y"
  main.py config      -> painel de configurações (Telegram e avisos)
  main.py testar      -> mostra ao vivo o que o alerta está lendo
"""
import os
import sys

if os.name != "nt":
    sys.exit("O MU Alerta só roda no Windows.")

modo = sys.argv[1].lower() if len(sys.argv) > 1 else ""
if modo in ("calibrar", "config", "testar"):
    from mu_alerta.gui import abrir
    abrir(modo)
else:
    from mu_alerta.app import principal
    principal()
