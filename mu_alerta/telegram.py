# -*- coding: utf-8 -*-
"""Envio pelo Telegram (sem bibliotecas extras) e leitura de comandos do seu chat."""
import json
import logging
import threading
import time
import urllib.parse
import urllib.request
import uuid

log = logging.getLogger("mu_alerta")
API = "https://api.telegram.org/bot%s/%s"


class Telegram:
    def __init__(self, token, chat_id):
        self.token = (token or "").strip()
        self.chat_id = str(chat_id or "").strip()

    @property
    def ok(self):
        return bool(self.token and self.chat_id)

    def _chamar(self, metodo, dados=None, timeout=30, cabecalhos=None):
        req = urllib.request.Request(API % (self.token, metodo), data=dados, headers=cabecalhos or {})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))

    def texto(self, msg, tentativas=3):
        if not self.ok:
            return False
        dados = urllib.parse.urlencode({"chat_id": self.chat_id, "text": msg}).encode()
        return self._repetir(lambda: self._chamar("sendMessage", dados, 15), tentativas)

    def foto(self, imagem, legenda="", nome="morte.jpg", tentativas=3):
        if not self.ok:
            return False
        fronteira = uuid.uuid4().hex
        partes = []
        for campo, valor in (("chat_id", self.chat_id), ("caption", legenda[:1000])):
            partes.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n"
                           % (fronteira, campo, valor)).encode("utf-8"))
        tipo = "image/png" if nome.endswith(".png") else "image/jpeg"
        partes.append(("--%s\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"%s\"\r\n"
                       "Content-Type: %s\r\n\r\n" % (fronteira, nome, tipo)).encode("utf-8"))
        corpo = b"".join(partes) + imagem + ("\r\n--%s--\r\n" % fronteira).encode("utf-8")
        cab = {"Content-Type": "multipart/form-data; boundary=" + fronteira}
        if self._repetir(lambda: self._chamar("sendPhoto", corpo, 60, cab), tentativas):
            return True
        return self.texto(legenda + "\n(o print não foi enviado)", 1)

    @staticmethod
    def _repetir(f, tentativas):
        for i in range(max(1, tentativas)):
            try:
                f()
                return True
            except Exception as e:
                log.warning("Telegram falhou (tentativa %d): %s", i + 1, e)
                time.sleep(2 * (i + 1))
        return False

    def _responder_id(self, chat_id):
        msg = ("Seu ID de chat é: %s\n\nCopie esse número e cole no campo \"ID do chat\" "
               "do painel do MU Alerta. Depois clique em salvar." % chat_id)
        dados = urllib.parse.urlencode({"chat_id": chat_id, "text": msg}).encode()
        try:
            self._chamar("sendMessage", dados, 15)
        except Exception as e:
            log.warning("Telegram: não consegui responder o ID para outro chat: %s", e)

    def ouvir_comandos(self, ao_receber, parar):
        """Fica lendo mensagens novas do SEU chat e chama ao_receber(comando, argumento).
        Mensagens de outro chat não viram comando: a pessoa só recebe, uma vez, o ID do chat dela,
        para colar no painel do MU Alerta (versão para amigos usando o mesmo bot)."""
        if not self.ok:
            return
        offset = None
        respondidos = set()
        try:  # descarta o que chegou com o programa fechado
            r = self._chamar("getUpdates?timeout=0", timeout=15)
            if r.get("result"):
                offset = r["result"][-1]["update_id"] + 1
        except Exception as e:
            log.warning("Telegram: não consegui ler os comandos: %s", e)
        while not parar.is_set():
            try:
                q = "getUpdates?timeout=25" + ("&offset=%d" % offset if offset else "")
                r = self._chamar(q, timeout=35)
                for u in r.get("result", []):
                    offset = u["update_id"] + 1
                    m = u.get("message") or {}
                    outro = str((m.get("chat") or {}).get("id"))
                    if outro != self.chat_id:
                        if m and outro not in respondidos:
                            respondidos.add(outro)
                            self._responder_id(outro)
                        continue
                    txt = (m.get("text") or "").strip()
                    if txt.startswith("/"):
                        cmd, _, arg = txt[1:].partition(" ")
                        cmd = cmd.split("@")[0].lower()
                        threading.Thread(target=ao_receber, args=(cmd, arg.strip()), daemon=True).start()
            except Exception as e:
                log.debug("getUpdates: %s", e)
                parar.wait(10)


def descobrir_chat(token):
    """Depois de mandar um 'oi' para o bot, devolve (id, nome) do último chat que falou com ele."""
    t = Telegram(token, "x")
    r = t._chamar("getUpdates", timeout=15)
    chats = [u["message"]["chat"] for u in r.get("result", []) if "message" in u]
    if not chats:
        return None, None
    c = chats[-1]
    return str(c["id"]), c.get("first_name") or c.get("title") or ""
