# -*- coding: utf-8 -*-
"""Janelas do MU no Windows: achar, capturar a imagem (mesmo atrás de outras) e piscar.
Só lê a imagem da janela; não mexe na memória do jogo nem manda teclas."""
import ctypes
import ctypes.wintypes as wt
import os

from .imagem import Quadro

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

try:  # coordenadas certas com zoom do Windows (125%, 150%...)
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


class FLASHWINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("hwnd", wt.HWND), ("dwFlags", wt.DWORD),
                ("uCount", wt.UINT), ("dwTimeout", wt.DWORD)]


WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
user32.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.IsIconic.argtypes = [wt.HWND]
user32.IsWindow.argtypes = [wt.HWND]
user32.GetWindowTextLengthW.argtypes = [wt.HWND]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.GetDC.argtypes = [wt.HWND]
user32.GetDC.restype = wt.HDC
user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
user32.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
user32.FlashWindowEx.argtypes = [ctypes.POINTER(FLASHWINFO)]
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
kernel32.CreateMutexW.restype = wt.HANDLE
gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wt.HBITMAP
gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi32.SelectObject.restype = wt.HGDIOBJ
gdi32.BitBlt.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                         wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD]
gdi32.GetDIBits.argtypes = [wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p,
                            ctypes.POINTER(BITMAPINFO), wt.UINT]
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wt.HDC]

PW_CLIENTONLY_FULLCONTENT = 3
SRCCOPY = 0x00CC0020


def nome_exe(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    hproc = kernel32.OpenProcess(0x1000, False, pid.value)  # só consulta o nome do .exe
    if not hproc:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        tam = wt.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(tam)):
            return os.path.basename(buf.value).lower()
        return ""
    finally:
        kernel32.CloseHandle(hproc)


def titulo(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def existe(hwnd):
    return bool(user32.IsWindow(hwnd))


def minimizada(hwnd):
    return bool(user32.IsIconic(hwnd))


def todas_janelas():
    res = []

    def cb(hwnd, _lp):
        if hwnd and user32.IsWindowVisible(hwnd):
            t = titulo(hwnd)
            if t:
                res.append((hwnd, t, nome_exe(hwnd)))
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return res


def janelas_mu(cfg):
    procs = [p.lower() for p in cfg.get("processos") or []]
    filtro = (cfg.get("titulo_contem") or "").lower()
    res = []
    for hwnd, t, exe in todas_janelas():
        if procs and exe not in procs:
            continue
        if filtro and filtro not in t.lower():
            continue
        res.append((hwnd, t))
    return res


def _tudo_preto(buf, w, h):
    for k in range(64):
        i = (((k * 53) % h) * w + (k * 37) % w) * 4
        if buf[i] or buf[i + 1] or buf[i + 2]:
            return False
    return True


def capturar(hwnd):
    """Quadro da área do jogo, ou None (minimizada, fechada, sem imagem)."""
    if not user32.IsWindow(hwnd) or user32.IsIconic(hwnd):
        return None
    rc = wt.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rc)):
        return None
    w, h = rc.right, rc.bottom
    if w < 50 or h < 50:
        return None
    hdc_win = user32.GetDC(hwnd)
    if not hdc_win:
        return None
    hdc_mem = gdi32.CreateCompatibleDC(hdc_win)
    bmp = gdi32.CreateCompatibleBitmap(hdc_win, w, h)
    try:
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = w
        bmi.bmiHeader.biHeight = -h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        buf = ctypes.create_string_buffer(w * h * 4)
        for metodo in ("print", "blt"):
            antigo = gdi32.SelectObject(hdc_mem, bmp)
            if metodo == "print":
                ok = user32.PrintWindow(hwnd, hdc_mem, PW_CLIENTONLY_FULLCONTENT)
            else:
                ok = gdi32.BitBlt(hdc_mem, 0, 0, w, h, hdc_win, 0, 0, SRCCOPY)
            gdi32.SelectObject(hdc_mem, antigo)
            if not ok or gdi32.GetDIBits(hdc_mem, bmp, 0, h, buf, ctypes.byref(bmi), 0) != h:
                continue
            dados = buf.raw
            if not _tudo_preto(dados, w, h):
                return Quadro(w, h, dados)
        return None
    finally:
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(hwnd, hdc_win)


def piscar(hwnd):
    fi = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, 3 | 12, 0, 0)  # pisca até você clicar
    user32.FlashWindowEx(ctypes.byref(fi))


_mutex = None


def instancia_unica(nome="MU_ALERTA_2_unico"):
    """False se o programa já estiver aberto."""
    global _mutex
    _mutex = kernel32.CreateMutexW(None, False, nome)
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


def mensagem(texto, titulo_janela="MU Alerta"):
    user32.MessageBoxW(None, texto, titulo_janela, 0x40 | 0x10000)
