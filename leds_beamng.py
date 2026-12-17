"""
Leds BeamNG: BeamNG.drive RPM on the LEDs of Logitech wheels (G923 / G29 / G920).

Data sources (uses whichever is arriving, mod first):
  1. "g923leds" mod (beamng_mod folder, port 4445): sends the RPM and the REAL rev
     limiter of the car you drive. Most accurate.
  2. BeamNG OutGauge (port 4444): RPM only. The limiter is detected when the engine
     sits on it with full throttle.

Window:
  - "Automatic redline": uses the game's limiter (or the detected one).
  - Off: uses the redline you pick with the slider.
  - "First LED": at what % of the redline the first LED lights up.
  - "Flash on crash": if the car's damage jumps, all LEDs flash for 3 s (mod only).
  - Language: English / Español.
Settings are saved in ajustes.json.

Usage:
  python leds_beamng.py                # normal
  python leds_beamng.py --no-wheel     # test the window without a wheel
  python leds_beamng.py --lang es      # start in Spanish
"""

import argparse
import collections
import ctypes
import json
import os
import socket
import struct
import sys
import time
import tkinter as tk
from tkinter import messagebox

# Como .exe (PyInstaller), la DLL y los ajustes van junto al .exe, no en la carpeta temporal.
AQUI = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
DLL_NAME = "LogitechSteeringWheelEnginesWrapper.dll"
ARCHIVO_AJUSTES = os.path.join(AQUI, "ajustes.json")

# Paquete del mod: format, rpm, maxRPM, idleRPM, throttle, shouldShift[, damage]
MOD = struct.Struct("<4sffffi")
MOD_DANO = struct.Struct("<4sffffif")
# Paquete OutGauge: time, car, flags, gear, plid, speed, rpm, turbo, engTemp, fuel,
# oilPressure, oilTemp, dashLights, showLights, throttle, brake, clutch
OUTGAUGE = struct.Struct("<I4sHBBfffffffIIfff")

LLENO = 0.97  # los LEDs se llenan y parpadean al 97 % del corte (el limitador hace bajar las RPM un 3 %)
CHOQUE_SEGUNDOS = 3.0   # cuanto dura el parpadeo despues de un choque
CHOQUE_VENTANA = 0.3    # el dano tiene que subir de golpe, dentro de este tiempo

IDIOMAS = {"en": "English", "es": "Español"}
TEXTOS = {
    "en": {
        "esperando": "Waiting for BeamNG...",
        "automatico": "Automatic redline (from the game)",
        "corte_manual": "Manual redline (RPM)",
        "primer_led": "First LED (% of redline)",
        "aviso_choque": "Flash on crash (needs the mod)",
        "choque_minimo": "Minimum hit to flash (lower = more sensitive)",
        "idioma": "Language",
        "del_juego": "from game",
        "detectado": "detected",
        "manual": "manual",
        "manual_detectar": "manual (hit the rev limiter to detect it)",
        "info": "Redline {corte} ({origen})  -  data: {fuente}",
        "ultimo_choque": "Last crash: hit of {golpe}",
        "sdk_fallo": "The Logitech SDK could not start. Is G HUB running?",
        "falta_dll": "{dll} is missing next to this file (x64 version from the Logitech SDK).",
        "sin_volante": "Warning: the SDK did not find the wheel. Is it plugged in and G HUB running?",
        "ffb": "To keep force feedback: in BeamNG, Controls > Steering (axis) > FFB options, "
               "turn on 'Use Logitech features'.",
        "escuchando": "Listening for the mod on port {mod} and OutGauge on port {og}. Close the window to quit.",
        "puerto_ocupado": "Port {puerto} is already in use. Is Leds BeamNG already open?",
        "error": "Leds BeamNG - error",
    },
    "es": {
        "esperando": "Esperando a BeamNG...",
        "automatico": "Corte automático (del juego)",
        "corte_manual": "Corte manual (RPM)",
        "primer_led": "Primer LED (% del corte)",
        "aviso_choque": "Parpadear al chocar (necesita el mod)",
        "choque_minimo": "Golpe mínimo para avisar (más bajo = más sensible)",
        "idioma": "Idioma",
        "del_juego": "del juego",
        "detectado": "detectado",
        "manual": "manual",
        "manual_detectar": "manual (lleva el motor al limitador para detectarlo)",
        "info": "Corte {corte} ({origen})  -  datos: {fuente}",
        "ultimo_choque": "Último choque: golpe de {golpe}",
        "sdk_fallo": "El SDK de Logitech no se pudo iniciar. ¿Está abierto G HUB?",
        "falta_dll": "Falta {dll} junto a este archivo (versión x64 del SDK de Logitech).",
        "sin_volante": "Aviso: el SDK no encontró el volante. ¿Está conectado y G HUB abierto?",
        "ffb": "Para no perder el force feedback: en BeamNG, Controles > Dirección (eje) > "
               "Opciones del FFB, activa 'Usar funciones de Logitech'.",
        "escuchando": "Escuchando el mod en el puerto {mod} y OutGauge en el {og}. Cierra la ventana para salir.",
        "puerto_ocupado": "El puerto {puerto} ya está en uso. ¿Ya está abierto Leds BeamNG?",
        "error": "Leds BeamNG - error",
    },
}


class DetectorChoque:
    """Avisa cuando el dano del auto sube de golpe."""

    def __init__(self):
        self.historial = collections.deque()
        self.hasta = 0.0      # parpadear hasta este momento
        self.ultimo_golpe = 0.0

    def muestra(self, ahora, dano, minimo):
        if self.historial and dano < self.historial[-1][1]:
            self.historial.clear()  # reiniciaste el auto: el dano volvio a 0
        self.historial.append((ahora, dano))
        while ahora - self.historial[0][0] > CHOQUE_VENTANA:
            self.historial.popleft()
        golpe = dano - self.historial[0][1]
        if golpe >= minimo:
            if ahora >= self.hasta:
                self.ultimo_golpe = golpe
            self.hasta = ahora + CHOQUE_SEGUNDOS
            self.historial.clear()
            self.historial.append((ahora, dano))
        return ahora < self.hasta


class Calibrador:
    """Para OutGauge: detecta el corte con RPM y velocidad estables y el acelerador a fondo."""

    VENTANA = 0.5        # segundos que tiene que durar la meseta
    VARIACION = 0.05     # el limitador hace oscilar las RPM; tolera 5 %
    ACELERADOR = 0.9
    RPM_MINIMA = 1500

    def __init__(self):
        self.historial = collections.deque()

    def reiniciar(self):
        self.historial.clear()

    def muestra(self, ahora, rpm, velocidad, acelerador):
        if acelerador < self.ACELERADOR or rpm < self.RPM_MINIMA:
            self.historial.clear()
            return None
        self.historial.append((ahora, rpm, velocidad))
        while ahora - self.historial[0][0] > self.VENTANA:
            self.historial.popleft()
        if ahora - self.historial[0][0] < self.VENTANA * 0.9:
            return None
        rpms = [r for _, r, _ in self.historial]
        vels = [v for _, _, v in self.historial]
        if (max(rpms) - min(rpms)) / max(rpms) > self.VARIACION:
            return None
        # Arrancada patinando el embrague: RPM quietas pero el auto acelera.
        if max(vels) - min(vels) > 1.0:  # m/s
            return None
        return round(max(rpms) / 50) * 50


class Volante:
    """Envuelve el SDK de Logitech."""

    def __init__(self, dll_path, hwnd, error_msg):
        self.sdk = ctypes.WinDLL(dll_path)
        self.sdk.LogiSteeringInitializeWithWindow.argtypes = [ctypes.c_bool, ctypes.c_void_p]
        self.sdk.LogiSteeringInitializeWithWindow.restype = ctypes.c_bool
        self.sdk.LogiUpdate.restype = ctypes.c_bool
        self.sdk.LogiIsConnected.argtypes = [ctypes.c_int]
        self.sdk.LogiIsConnected.restype = ctypes.c_bool
        self.sdk.LogiPlayLeds.argtypes = [ctypes.c_int, ctypes.c_float, ctypes.c_float, ctypes.c_float]
        self.sdk.LogiPlayLeds.restype = ctypes.c_bool
        if not self.sdk.LogiSteeringInitializeWithWindow(False, hwnd):
            raise RuntimeError(error_msg)
        # LogiUpdate le quita el force feedback a BeamNG, asi que se llama UNA sola vez:
        # basta para que el SDK encuentre el volante y acepte las ordenes de LEDs.
        self.sdk.LogiUpdate()
        self.volantes = [i for i in range(4) if self.sdk.LogiIsConnected(i)]

    def leds(self, rpm, primer_led, lleno):
        for i in self.volantes:
            self.sdk.LogiPlayLeds(i, rpm, primer_led, lleno)

    def apagar(self):
        self.leds(0, 1, 2)
        self.sdk.LogiSteeringShutdown()


class SinVolante:
    def leds(self, rpm, primer_led, lleno):
        pass

    def apagar(self):
        pass


def socket_udp(puerto):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", puerto))
    s.setblocking(False)
    return s


def ultimo_paquete(sock):
    """Vacia la cola y devuelve solo el paquete mas reciente (o None)."""
    ultimo = None
    while True:
        try:
            ultimo = sock.recv(256)
        except (BlockingIOError, ConnectionResetError):
            return ultimo


class App:
    def __init__(self, args):
        ajustes = self.cargar_ajustes()
        self.calibrador = Calibrador()
        self.choques = DetectorChoque()
        self.choque = False
        self.detectado = None          # corte detectado por OutGauge
        self.t_mod = self.t_og = 0.0   # ultima vez que llego cada fuente

        idioma = args.lang or ajustes.get("idioma", "en")
        self.idioma = idioma if idioma in TEXTOS else "en"

        self.root = tk.Tk()
        self.root.title("Leds BeamNG")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.salir)
        self.vivo = True

        self.txt_rpm = tk.StringVar(value=self.t("esperando"))
        self.txt_info = tk.StringVar(value="")
        tk.Label(self.root, textvariable=self.txt_rpm, font=("Segoe UI", 18, "bold")).pack(padx=12, pady=(10, 0))
        tk.Label(self.root, textvariable=self.txt_info, font=("Segoe UI", 9)).pack()

        self.automatico = tk.BooleanVar(value=ajustes.get("automatico", True))
        self.corte_manual = tk.IntVar(value=ajustes.get("corte_manual", 7000))
        self._corte_guardado = self.corte_manual.get()
        self.inicio = tk.IntVar(value=ajustes.get("primer_led", 60))
        self.aviso_choque = tk.BooleanVar(value=ajustes.get("aviso_choque", True))
        self.choque_minimo = tk.IntVar(value=ajustes.get("choque_minimo", 1000))

        # Cada widget con texto se guarda con su clave, para poder cambiar de idioma en vivo.
        self.widgets = {}
        self.widgets["automatico"] = tk.Checkbutton(self.root, variable=self.automatico,
                                                    command=self.guardar_ajustes)
        self.widgets["automatico"].pack(anchor="w", padx=12, pady=(6, 0))
        self.widgets["corte_manual"] = tk.Scale(self.root, from_=2000, to=12000, resolution=100,
                                                orient="horizontal", length=320, variable=self.corte_manual,
                                                command=self.corte_movido)
        self.widgets["corte_manual"].pack(padx=12)
        self.widgets["primer_led"] = tk.Scale(self.root, from_=30, to=95, resolution=5,
                                              orient="horizontal", length=320, variable=self.inicio,
                                              command=lambda _v: self.guardar_ajustes())
        self.widgets["primer_led"].pack(padx=12)
        self.widgets["aviso_choque"] = tk.Checkbutton(self.root, variable=self.aviso_choque,
                                                      command=self.guardar_ajustes)
        self.widgets["aviso_choque"].pack(anchor="w", padx=12, pady=(6, 0))
        self.widgets["choque_minimo"] = tk.Scale(self.root, from_=100, to=10000, resolution=100,
                                                 orient="horizontal", length=320, variable=self.choque_minimo,
                                                 command=lambda _v: self.guardar_ajustes())
        self.widgets["choque_minimo"].pack(padx=12)

        fila = tk.Frame(self.root)
        fila.pack(anchor="w", padx=12, pady=(4, 4))
        self.widgets["idioma"] = tk.Label(fila)
        self.widgets["idioma"].pack(side="left")
        self.var_idioma = tk.StringVar(value=IDIOMAS[self.idioma])
        tk.OptionMenu(fila, self.var_idioma, *IDIOMAS.values(), command=self.cambiar_idioma).pack(side="left")
        # Avisos dentro de la ventana (el .exe no tiene consola).
        self.avisos = []
        self.txt_avisos = tk.StringVar(value="")
        tk.Label(self.root, textvariable=self.txt_avisos, font=("Segoe UI", 8), fg="#a04000",
                 wraplength=330, justify="left").pack(anchor="w", padx=12, pady=(0, 10))
        self.poner_textos()
        self.root.update()

        self.sock_mod = self.abrir_puerto(args.mod_port)
        self.sock_og = self.abrir_puerto(args.port)

        if args.no_wheel:
            self.volante = SinVolante()
        else:
            dll = os.path.join(AQUI, DLL_NAME)
            if not os.path.exists(dll):
                self.error_fatal(self.t("falta_dll", dll=DLL_NAME))
            try:
                self.volante = Volante(dll, int(self.root.wm_frame(), 16), self.t("sdk_fallo"))
            except (OSError, RuntimeError) as e:
                self.error_fatal(str(e))
            if not self.volante.volantes:
                self.avisos.append("sin_volante")
            self.avisos.append("ffb")
            self.poner_textos()

        print(self.t("escuchando", mod=args.mod_port, og=args.port))

    def abrir_puerto(self, puerto):
        try:
            return socket_udp(puerto)
        except OSError:
            self.error_fatal(self.t("puerto_ocupado", puerto=puerto))

    def error_fatal(self, mensaje):
        print(mensaje)
        messagebox.showerror(self.t("error"), mensaje, parent=self.root)
        self.root.destroy()
        sys.exit(1)

    # --- idioma ---
    def t(self, clave, **valores):
        return TEXTOS[self.idioma][clave].format(**valores)

    def poner_textos(self):
        if hasattr(self, "txt_avisos"):
            self.txt_avisos.set("\n".join(self.t(a) for a in self.avisos))
        for clave, w in self.widgets.items():
            if isinstance(w, tk.Scale):
                w.config(label=self.t(clave))
            else:
                w.config(text=self.t(clave))

    def cambiar_idioma(self, nombre):
        self.idioma = next(c for c, n in IDIOMAS.items() if n == nombre)
        self.poner_textos()
        if self.txt_rpm.get() in (TEXTOS["en"]["esperando"], TEXTOS["es"]["esperando"]):
            self.txt_rpm.set(self.t("esperando"))
        self.guardar_ajustes()

    # --- ajustes ---
    def cargar_ajustes(self):
        try:
            with open(ARCHIVO_AJUSTES, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def guardar_ajustes(self):
        with open(ARCHIVO_AJUSTES, "w", encoding="utf-8") as f:
            json.dump({"automatico": self.automatico.get(), "corte_manual": self.corte_manual.get(),
                       "primer_led": self.inicio.get(), "aviso_choque": self.aviso_choque.get(),
                       "choque_minimo": self.choque_minimo.get(), "idioma": self.idioma}, f, indent=2)

    def corte_movido(self, valor):
        # Mover la barra significa que quieres tu propio corte.
        # (Tk tambien llama a esto al crear la barra: se ignora si el valor no cambio.)
        if int(float(valor)) != self._corte_guardado:
            self._corte_guardado = int(float(valor))
            self.automatico.set(False)
            self.guardar_ajustes()

    def salir(self):
        self.vivo = False

    # --- lectura de datos ---
    def leer(self, ahora):
        """Devuelve (rpm, corte_del_juego_o_None, fuente) o None si no hay datos."""
        datos = ultimo_paquete(self.sock_mod)
        if datos and len(datos) >= MOD.size and datos[:4] == b"LEDB":
            if len(datos) >= MOD_DANO.size:
                _, rpm, max_rpm, _, _, _, dano = MOD_DANO.unpack_from(datos)
                self.choque = self.choques.muestra(ahora, dano, self.choque_minimo.get())
            else:
                _, rpm, max_rpm, _, _, _ = MOD.unpack_from(datos)  # mod viejo, sin dano
            self.t_mod = ahora
            return rpm, (max_rpm if max_rpm > 500 else None), "mod"

        datos = ultimo_paquete(self.sock_og)
        if ahora - self.t_mod < 1.0:
            return None  # el mod esta funcionando: OutGauge sobra
        # Solo paquetes OutGauge de verdad (BeamNG tambien puede mandar MotionSim "BNG1" a este puerto).
        if datos and len(datos) in (92, 96) and datos[4:8] == b"beam":
            campos = OUTGAUGE.unpack_from(datos)
            velocidad, rpm, acelerador = campos[5], campos[6], campos[14]
            self.t_og = ahora
            nuevo = self.calibrador.muestra(ahora, rpm, velocidad, acelerador)
            if nuevo:
                self.detectado = nuevo
            if self.detectado and rpm > self.detectado / LLENO * 1.02:
                self.detectado = round(rpm / 50) * 50  # el corte real es mas alto
            return rpm, self.detectado, "outgauge"
        return None

    # --- bucle principal ---
    def correr(self):
        rpm, corte_juego, fuente = 0.0, None, None
        try:
            while self.vivo:
                ahora = time.monotonic()
                lectura = self.leer(ahora)
                if lectura:
                    rpm, corte_juego, fuente = lectura

                if ahora - max(self.t_mod, self.t_og) > 0.5:
                    self.txt_rpm.set(self.t("esperando"))
                    self.txt_info.set("")
                    self.volante.leds(0, 1, 2)  # juego en pausa o cerrado
                elif lectura:
                    if self.automatico.get() and corte_juego:
                        corte = corte_juego
                        origen = self.t("del_juego" if fuente == "mod" else "detectado")
                    else:
                        corte = float(self.corte_manual.get())
                        origen = self.t("manual" if not self.automatico.get() else "manual_detectar")
                    lleno = corte * LLENO
                    primer_led = corte * self.inicio.get() / 100
                    self.txt_rpm.set(f"{rpm:,.0f} rpm")
                    info = self.t("info", corte=f"{corte:,.0f}", origen=origen, fuente=fuente)
                    if self.choques.ultimo_golpe:
                        info += "\n" + self.t("ultimo_choque", golpe=f"{self.choques.ultimo_golpe:,.0f}")
                    self.txt_info.set(info)

                    if self.choque and self.aviso_choque.get():
                        # Choque: todos los LEDs intermitentes, como en un volante de F1.
                        if int(ahora * 4) % 2:
                            self.volante.leds(100000, 1, 2)
                        else:
                            self.volante.leds(0, 1, 2)
                    elif rpm >= lleno and int(ahora * 8) % 2:
                        self.volante.leds(0, 1, 2)  # parpadeo: hora de cambiar
                    else:
                        self.volante.leds(rpm, primer_led, lleno)

                self.root.update()
                time.sleep(0.005)
        except KeyboardInterrupt:
            pass
        finally:
            self.volante.apagar()
            self.sock_mod.close()
            self.sock_og.close()
            self.root.destroy()


def main():
    ap = argparse.ArgumentParser(description="Leds BeamNG: BeamNG.drive RPM on Logitech wheel LEDs")
    ap.add_argument("--port", "--puerto", type=int, default=4444, help="OutGauge port (default 4444)")
    ap.add_argument("--mod-port", "--puerto-mod", type=int, default=4445,
                    help="g923leds mod port (default 4445)")
    ap.add_argument("--no-wheel", "--sin-volante", action="store_true", help="test without a wheel")
    ap.add_argument("--lang", choices=sorted(IDIOMAS), help="language: en (default) or es")
    App(ap.parse_args()).correr()


if __name__ == "__main__":
    main()
