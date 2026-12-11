# -*- coding: utf-8 -*-
"""Janelas de configuração: calibração com cliques, painel de opções e teste ao vivo."""
import os
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import config
from .imagem import Quadro, amostra, cor_parecida, cor_viva, hp_orbe, interface_visivel
from .texto import achar_kills, mapa_do_titulo, personagem_do_titulo

MAX_W, MAX_H = 1100, 680


def _janelas():
    from . import janelas
    return janelas


def _nome_janela(hwnd, titulo):
    p = personagem_do_titulo(titulo)
    m, c = mapa_do_titulo(titulo)
    return "%s%s" % (p or titulo[:50], " - %s" % m if m else "")


# =====================================================================
# Calibração
# =====================================================================

PASSOS = [
    ("hp_topo", "ponto", "1/5  Deixe o personagem com o HP CHEIO. Clique perto do TOPO da bola de HP, ainda dentro do vermelho."),
    ("hp_fundo", "ponto", "2/5  Clique perto do FUNDO da bola de HP, ainda dentro do vermelho (evite o número branco)."),
    ("ui", "ponto", "3/5  Clique num pedaço FIXO da moldura, que nunca muda de cor (o metal ao lado da bola de HP)."),
    ("frase_morte", "caixa", "4/5  Arraste um retângulo na faixa de baixo onde aparece \"Fulano matou Ciclano\". "
                             "Se o retângulo amarelo já cobre essa faixa, clique em \"Manter\"."),
    ("hp_numero", "caixa", "5/5  (Opcional) Arraste um retângulo em volta do NÚMERO do HP, só se quiser ler o HP pelo número. "
                           "Senão, clique em \"Pular\"."),
]


class Calibracao:
    def __init__(self, raiz):
        self.raiz = raiz
        raiz.title("MU Alerta - Calibrar")
        self.cal = config.carregar_calib()
        self.quadro = None
        self.hwnd = None
        self.escala = 1.0
        self.passo = 0
        self.inicio_caixa = None
        self.caixa_id = None

        topo = ttk.Frame(raiz, padding=6)
        topo.pack(fill="x")
        ttk.Label(topo, text="Janela do MU:").pack(side="left")
        self.combo = ttk.Combobox(topo, width=55, state="readonly")
        self.combo.pack(side="left", padx=4)
        ttk.Button(topo, text="Atualizar lista", command=self.listar).pack(side="left")
        ttk.Button(topo, text="Capturar", command=self.capturar).pack(side="left", padx=4)
        ttk.Button(topo, text="Abrir um print...", command=self.abrir_print).pack(side="left")

        self.instr = ttk.Label(raiz, text="", padding=6, wraplength=MAX_W, font=("Segoe UI", 11, "bold"))
        self.instr.pack(fill="x")
        self.canvas = tk.Canvas(raiz, width=800, height=500, bg="#222", cursor="crosshair")
        self.canvas.pack()
        self.canvas.bind("<ButtonPress-1>", self.apertou)
        self.canvas.bind("<B1-Motion>", self.arrastou)
        self.canvas.bind("<ButtonRelease-1>", self.soltou)

        baixo = ttk.Frame(raiz, padding=6)
        baixo.pack(fill="x")
        self.bt_manter = ttk.Button(baixo, text="Manter", command=self.manter)
        self.bt_manter.pack(side="left")
        ttk.Button(baixo, text="Voltar um passo", command=self.voltar).pack(side="left", padx=4)
        self.bt_salvar = ttk.Button(baixo, text="Salvar calibração", command=self.salvar)
        self.bt_salvar.pack(side="right")
        self.status = ttk.Label(baixo, text="")
        self.status.pack(side="left", padx=10)
        self.listar()

    def listar(self):
        cfg = config.carregar_config()
        try:
            self.lista = _janelas().janelas_mu(cfg)
        except Exception:
            self.lista = []
        self.combo["values"] = [_nome_janela(h, t) for h, t in self.lista]
        if self.lista:
            self.combo.current(0)
            self.instr.config(text="Escolha a janela de um personagem logado e com HP cheio e clique em Capturar.")
        else:
            self.instr.config(text="Nenhuma janela do MU aberta. Abra o jogo e clique em Atualizar lista "
                                   "(ou use \"Abrir um print...\").")

    def capturar(self):
        if not self.lista:
            return
        self.hwnd = self.lista[self.combo.current()][0]
        q = _janelas().capturar(self.hwnd)
        if not q:
            messagebox.showwarning("MU Alerta", "Não consegui a imagem dessa janela. Ela está minimizada?")
            return
        self.mostrar(q)

    def abrir_print(self):
        arq = filedialog.askopenfilename(filetypes=[("Imagens", "*.png;*.jpg;*.jpeg;*.bmp")])
        if not arq:
            return
        from PIL import Image
        self.hwnd = None
        self.mostrar(Quadro.de_pil(Image.open(arq)))

    def mostrar(self, q):
        from PIL import ImageTk
        self.quadro = q
        self.escala = min(MAX_W / q.w, MAX_H / q.h, 1.0)
        img = q.pil().resize((int(q.w * self.escala), int(q.h * self.escala)))
        self.foto = ImageTk.PhotoImage(img)
        self.canvas.config(width=img.width, height=img.height)
        self.passo = 0
        self.desenhar()

    def desenhar(self):
        c = self.canvas
        c.delete("all")
        if not self.quadro:
            return
        c.create_image(0, 0, image=self.foto, anchor="nw")
        W, H = self.quadro.w * self.escala, self.quadro.h * self.escala
        for chave, tipo, _ in PASSOS:
            v = self.cal.get(chave)
            if not v:
                continue
            cor = "#ffd23f" if chave == "frase_morte" else "#3fd2ff"
            if tipo == "ponto":
                x, y = v[0] * W, v[1] * H
                c.create_oval(x - 5, y - 5, x + 5, y + 5, outline=cor, width=2)
                c.create_text(x + 8, y, text=chave, fill=cor, anchor="w")
            else:
                c.create_rectangle(v[0] * W, v[1] * H, v[2] * W, v[3] * H, outline=cor, width=2)
        if self.cal.get("hp_topo") and self.cal.get("hp_fundo"):
            (x1, y1), (x2, y2) = self.cal["hp_topo"], self.cal["hp_fundo"]
            c.create_line(x1 * W, y1 * H, x2 * W, y2 * H, fill="#3fd2ff", dash=(3, 3))
        if self.passo < len(PASSOS):
            chave, tipo, texto = PASSOS[self.passo]
            self.instr.config(text=texto)
            self.bt_manter.config(text="Pular" if chave == "hp_numero" else "Manter",
                                  state="normal" if tipo == "caixa" else "disabled")
        else:
            self.instr.config(text="Pronto. Confira os pontos e clique em \"Salvar calibração\".")
            self.bt_manter.config(state="disabled")

    def _frac(self, ev):
        W, H = self.quadro.w * self.escala, self.quadro.h * self.escala
        return [min(max(ev.x / W, 0.0), 1.0), min(max(ev.y / H, 0.0), 1.0)]

    def apertou(self, ev):
        if not self.quadro or self.passo >= len(PASSOS):
            return
        chave, tipo, _ = PASSOS[self.passo]
        if tipo == "ponto":
            self.marcar_ponto(chave, self._frac(ev))
        else:
            self.inicio_caixa = (ev.x, ev.y)

    def arrastou(self, ev):
        if self.inicio_caixa:
            if self.caixa_id:
                self.canvas.delete(self.caixa_id)
            self.caixa_id = self.canvas.create_rectangle(*self.inicio_caixa, ev.x, ev.y, outline="#ff5050", width=2)

    def soltou(self, ev):
        if not self.inicio_caixa:
            return
        x0, y0 = self.inicio_caixa
        self.inicio_caixa = None
        self.caixa_id = None
        if abs(ev.x - x0) < 8 or abs(ev.y - y0) < 6:
            return
        W, H = self.quadro.w * self.escala, self.quadro.h * self.escala
        caixa = [min(x0, ev.x) / W, min(y0, ev.y) / H, max(x0, ev.x) / W, max(y0, ev.y) / H]
        self.cal[PASSOS[self.passo][0]] = [round(v, 4) for v in caixa]
        self.passo += 1
        self.desenhar()

    def marcar_ponto(self, chave, frac):
        q = self.quadro
        cor = amostra(q, *q.ponto(*frac))
        if chave in ("hp_topo", "hp_fundo") and not cor_viva(cor):
            messagebox.showwarning("MU Alerta", "Esse ponto não parece a bola de HP cheia (cor lida: %s). "
                                                "Clique dentro do vermelho, com o HP cheio." % (cor,))
            return
        if chave == "ui":
            cores = [cor]
            if self.hwnd:
                for _ in range(3):
                    time.sleep(0.3)
                    q2 = _janelas().capturar(self.hwnd)
                    if q2:
                        cores.append(amostra(q2, *q2.ponto(*frac)))
            if not all(cor_parecida(cores[0], c, 15) for c in cores):
                messagebox.showwarning("MU Alerta", "Esse ponto muda de cor. Escolha um pedaço parado da moldura.")
                return
            self.cal["ui_cor"] = list(cores[0])
        self.cal[chave] = [round(v, 4) for v in frac]
        self.passo += 1
        self.desenhar()

    def manter(self):
        if self.passo < len(PASSOS):
            if PASSOS[self.passo][0] == "hp_numero":
                self.cal["hp_numero"] = None
            self.passo += 1
            self.desenhar()

    def voltar(self):
        if self.passo > 0:
            self.passo -= 1
            self.desenhar()

    def salvar(self):
        if not config.calib_pronta(self.cal):
            messagebox.showwarning("MU Alerta", "Faltam os passos 2 e 3 (fundo da bola de HP e moldura).")
            return
        if self.quadro:
            hp = hp_orbe(self.quadro, self.cal)
            ok_ui = interface_visivel(self.quadro, self.cal)
            if hp is not None and hp < 0.8 or not ok_ui:
                if not messagebox.askyesno("MU Alerta", "Na imagem calibrada o HP lido foi %s e a moldura %s. "
                                           "Salvar mesmo assim?" % ("?" if hp is None else "%d%%" % (hp * 100),
                                                                     "foi reconhecida" if ok_ui else "NÃO foi reconhecida")):
                    return
        config.salvar_calib(self.cal)
        messagebox.showinfo("MU Alerta", "Calibração salva. Se mudar a resolução das janelas, calibre de novo.")
        self.raiz.destroy()


# =====================================================================
# Painel de configurações
# =====================================================================

class Painel:
    def __init__(self, raiz):
        self.raiz = raiz
        raiz.title("MU Alerta - Configurações")
        self.cfg = config.carregar_config()
        f = ttk.Frame(raiz, padding=12)
        f.pack(fill="both", expand=True)
        self.vars = {}
        linha = [0]

        def campo(rotulo, chave, tipo="texto", **kw):
            ttk.Label(f, text=rotulo).grid(row=linha[0], column=0, sticky="w", pady=3)
            v = self.cfg.get(chave)
            if tipo == "bool":
                var = tk.BooleanVar(value=bool(v))
                w = ttk.Checkbutton(f, variable=var)
            elif tipo == "lista":
                var = tk.StringVar(value=", ".join(v or []))
                w = ttk.Entry(f, textvariable=var, width=45)
            elif tipo == "opcoes":
                var = tk.StringVar(value=v)
                w = ttk.Combobox(f, textvariable=var, values=kw["valores"], state="readonly", width=12)
            else:
                var = tk.StringVar(value="" if v is None else str(v))
                w = ttk.Entry(f, textvariable=var, width=45, show=kw.get("show", ""))
            w.grid(row=linha[0], column=1, sticky="w", pady=3)
            self.vars[chave] = (var, tipo)
            linha[0] += 1
            return w

        ttk.Label(f, text="Telegram", font=("Segoe UI", 10, "bold")).grid(row=linha[0], column=0, sticky="w"); linha[0] += 1
        campo("Token do bot (do @BotFather)", "telegram_token", show="•")
        campo("ID do chat", "telegram_chat_id")
        ttk.Button(f, text="Descobrir meu chat (mande um \"oi\" para o bot antes)",
                   command=self.descobrir).grid(row=linha[0], column=1, sticky="w"); linha[0] += 1
        ttk.Button(f, text="Mandar mensagem de teste", command=self.teste_telegram).grid(
            row=linha[0], column=1, sticky="w", pady=(0, 8)); linha[0] += 1
        campo("Aceitar comandos (/status, /print...)", "telegram_comandos", "bool")

        ttk.Label(f, text="Morte e HP", font=("Segoe UI", 10, "bold")).grid(row=linha[0], column=0, sticky="w", pady=(8, 0)); linha[0] += 1
        campo("Ler o HP pela", "modo_hp", "opcoes", valores=["orbe", "numero"])
        campo("Segundos com HP zerado para contar morte", "segundos_para_morte")
        campo("Ler quem matou na tela", "ler_matador", "bool")
        campo("Segundos esperando a frase \"X matou Y\"", "espera_matador")
        campo("Procurar a frase o tempo todo (mais CPU)", "procurar_frase_sempre", "bool")
        campo("Avisar HP baixo", "aviso_hp_baixo", "bool")
        campo("HP baixo abaixo de (%)", "hp_baixo_porcento")
        campo("Avisar quando um cliente fechar ou cair", "aviso_cliente_fechou", "bool")
        campo("Tocar som no PC", "som", "bool")
        campo("Salvar prints e relatório", "salvar_prints", "bool")
        campo("Executável do jogo", "processos", "lista")

        b = ttk.Frame(f)
        b.grid(row=linha[0], column=0, columnspan=2, pady=12, sticky="e")
        ttk.Button(b, text="Cancelar", command=raiz.destroy).pack(side="right")
        ttk.Button(b, text="Salvar", command=self.salvar).pack(side="right", padx=6)

    def _ler(self):
        cfg = dict(self.cfg)
        for chave, (var, tipo) in self.vars.items():
            v = var.get()
            if tipo == "lista":
                v = [p.strip() for p in v.split(",") if p.strip()]
            elif tipo == "texto" and isinstance(config.PADRAO.get(chave), (int, float)) and not isinstance(config.PADRAO.get(chave), bool):
                try:
                    v = float(str(v).replace(",", "."))
                except ValueError:
                    raise ValueError("\"%s\" precisa ser um número" % chave)
            elif tipo == "texto":
                v = str(v).strip()
            cfg[chave] = v
        return cfg

    def descobrir(self):
        from .telegram import descobrir_chat
        tok = self.vars["telegram_token"][0].get().strip()
        if not tok:
            messagebox.showwarning("MU Alerta", "Cole o token do bot primeiro.")
            return
        try:
            cid, nome = descobrir_chat(tok)
        except Exception as e:
            messagebox.showerror("MU Alerta", "Não consegui falar com o Telegram: %s" % e)
            return
        if not cid:
            messagebox.showinfo("MU Alerta", "Nenhuma mensagem encontrada. Mande um \"oi\" para o bot e tente de novo.\n\n"
                                             "Se o bot responder no Telegram com \"Seu ID de chat é...\", copie esse "
                                             "número, cole no campo \"ID do chat\" e salve.")
            return
        self.vars["telegram_chat_id"][0].set(cid)
        messagebox.showinfo("MU Alerta", "Chat encontrado: %s (%s)" % (nome, cid))

    def teste_telegram(self):
        from .telegram import Telegram
        t = Telegram(self.vars["telegram_token"][0].get(), self.vars["telegram_chat_id"][0].get())
        ok = t.texto("✅ MU Alerta conectado. Os avisos vão chegar aqui.", tentativas=1)
        (messagebox.showinfo if ok else messagebox.showerror)(
            "MU Alerta", "Mensagem enviada." if ok else "Não foi. Confira o token e o ID do chat.")

    def salvar(self):
        try:
            cfg = self._ler()
        except ValueError as e:
            messagebox.showerror("MU Alerta", str(e))
            return
        config.salvar_config(cfg)
        self.raiz.destroy()


# =====================================================================
# Teste ao vivo
# =====================================================================

class Teste:
    def __init__(self, raiz):
        self.raiz = raiz
        raiz.title("MU Alerta - Teste ao vivo")
        self.cfg = config.carregar_config()
        self.cal = config.carregar_calib()
        self.ocr = None
        f = ttk.Frame(raiz, padding=8)
        f.pack(fill="both", expand=True)
        self.txt = tk.Text(f, width=100, height=16, font=("Consolas", 10))
        self.txt.pack(fill="both", expand=True)
        b = ttk.Frame(f)
        b.pack(fill="x", pady=6)
        ttk.Button(b, text="Ler a faixa da frase agora", command=self.ler_frases).pack(side="left")
        ttk.Button(b, text="Testar a frase num print salvo...", command=self.testar_print).pack(side="left", padx=6)
        self.saida = tk.Text(f, width=100, height=10, font=("Consolas", 10))
        self.saida.pack(fill="both", expand=True)
        threading.Thread(target=self._carregar_ocr, daemon=True).start()
        self.atualizar()

    def _carregar_ocr(self):
        from .ocr import LeitorOCR
        self.ocr = LeitorOCR()
        self.escrever("Leitor de texto: %s" % ("pronto (%s)" % self.ocr.idioma if self.ocr.ok else "INDISPONÍVEL: %s" % self.ocr.erro))

    def escrever(self, texto):
        self.raiz.after(0, lambda: (self.saida.insert("end", texto + "\n"), self.saida.see("end")))

    def atualizar(self):
        linhas = [time.strftime("%H:%M:%S")]
        try:
            jan = _janelas()
            for hwnd, t in jan.janelas_mu(self.cfg):
                q = jan.capturar(hwnd)
                nome = _nome_janela(hwnd, t)
                if not q:
                    linhas.append("  %-40s sem imagem (minimizada?)" % nome)
                    continue
                ui = interface_visivel(q, self.cal)
                hp = hp_orbe(q, self.cal) if ui else None
                linhas.append("  %-40s interface: %-4s HP: %s" % (nome, "ok" if ui else "NÃO",
                                                                   "?" if hp is None else "%d%%" % (hp * 100)))
        except Exception as e:
            linhas.append("erro: %s" % e)
        self.txt.delete("1.0", "end")
        self.txt.insert("end", "\n".join(linhas))
        self.raiz.after(1000, self.atualizar)

    def _ocr_frase(self, q, nome):
        from .imagem import variantes_para_ocr
        lidas = []
        for img in variantes_para_ocr(q.recorte(self.cal["frase_morte"])):
            lidas.extend(l for l in self.ocr.ler(img) if l not in lidas)
        kills = achar_kills(lidas, self.cfg.get("palavras_morte") or ["matou"])
        self.escrever("%s -> leu: %s" % (nome, " | ".join(lidas) or "(nada)"))
        self.escrever("   frase de morte: %s" % (", ".join("%s matou %s" % k for k in kills) or "nenhuma"))

    def ler_frases(self):
        if not self.ocr or not self.ocr.ok:
            self.escrever("O leitor de texto ainda não está pronto.")
            return
        jan = _janelas()
        for hwnd, t in jan.janelas_mu(self.cfg):
            q = jan.capturar(hwnd)
            if q:
                self._ocr_frase(q, _nome_janela(hwnd, t))

    def testar_print(self):
        if not self.ocr or not self.ocr.ok:
            self.escrever("O leitor de texto ainda não está pronto.")
            return
        arq = filedialog.askopenfilename(filetypes=[("Imagens", "*.png;*.jpg;*.jpeg;*.bmp")])
        if arq:
            from PIL import Image
            self._ocr_frase(Quadro.de_pil(Image.open(arq)), os.path.basename(arq))


def abrir(tipo):
    raiz = tk.Tk()
    {"calibrar": Calibracao, "config": Painel, "testar": Teste}[tipo](raiz)
    raiz.mainloop()
