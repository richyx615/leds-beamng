[English](README.md) | **Español**

# Leds BeamNG

Las RPM de BeamNG.drive en los LEDs de los volantes Logitech (G923, G29, G920).

Enciende los LEDs de revoluciones de tu volante Logitech mientras juegas BeamNG.drive:

- Los LEDs se llenan con las RPM y **parpadean justo en el corte** de cada auto.
- **Corte automático real:** un mod pequeño lee el limitador del motor del auto que manejas (también autos de mods).
- **Parpadeo al chocar**, como en los volantes de F1.
- Ventana con barras para elegir el corte a mano, en qué % se enciende el primer LED y qué tan fuerte tiene que ser el golpe.
- Programa en **inglés y español** (se cambia en la ventana).

Probado con un **G923 (Xbox/PC)** en Windows 11 y BeamNG.drive 0.40. Debería funcionar con G29, G920 y G PRO Racing Wheel, pero no está probado.

## Requisitos

- Windows, con **Logitech G HUB** abierto.
- Nada más si usas **LedsBeamNG.exe** (de [Releases](https://github.com/richyx615/leds-beamng/releases)).
  Para usar el código fuente: **Python 3** de 64 bits ([python.org](https://www.python.org/downloads/)), sin librerías extra.
- La DLL del **Logitech Steering Wheel SDK** (gratis, ver abajo). No viene en este repositorio porque es de Logitech.

## Instalación

1. **Descarga `LedsBeamNG.zip`** de [Releases](https://github.com/richyx615/leds-beamng/releases) y descomprímelo
   (o descarga el código con el botón verde *Code → Download ZIP*).
2. **Consigue la DLL de Logitech:**
   - Descarga el SDK: https://www.logitechg.com/sdk/LogitechSteeringWheelSDK_8.75.30.zip
   - Dentro del zip, copia `Lib\GameEnginesWrapper\x64\LogitechSteeringWheelEnginesWrapper.dll`
     a la misma carpeta que `LedsBeamNG.exe` (o `leds_beamng.py`).
3. **Instala el mod de BeamNG** (manda el corte real y el daño del auto). En PowerShell, dentro de la carpeta:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\instalar_mod.ps1
   ```
   Después **reinicia BeamNG** (recargar el auto no basta la primera vez).
4. **Activa OutGauge en BeamNG** (por si el mod no está): *Options → Other → OutGauge*, IP `127.0.0.1`, puerto `4444`.
5. **Importante, para no perder el force feedback:** en BeamNG ve a
   *Controles → Vehículo → Dirección (eje) → Opciones del FFB* y activa **"Usar funciones de Logitech"**.
   Sin esto, el programa le quita el force feedback al juego.

## Uso

Con G HUB abierto, haz doble clic en **`LedsBeamNG.exe`** y elige Español en la ventana. Desde el código:

```powershell
python leds_beamng.py --lang es
```

La primera vez, Windows SmartScreen puede avisar porque el .exe no está firmado: haz clic en *Más información → Ejecutar de todas formas*.

Se abre una ventanita con las RPM y el corte. Si dice **"datos: mod"**, el mod está funcionando; si dice **"datos: outgauge"**, el programa detecta el corte cuando llevas el motor al limitador (o usa el de la barra). El idioma que elijas en la ventana se recuerda.

| Opción | Para qué |
|---|---|
| `--lang es` / `--lang en` | Idioma |
| `--no-wheel` | Probar la ventana sin volante |
| `--port 4444` | Puerto de OutGauge |
| `--mod-port 4445` | Puerto del mod |

Los ajustes de la ventana se guardan en `ajustes.json`.

## Problemas comunes

- **Pierdo el force feedback:** revisa el paso 5. Si ya se perdió, reinicia BeamNG.
- **No se encienden los LEDs:** G HUB tiene que estar abierto y la DLL en la misma carpeta que el programa.
- **Dice "datos: outgauge" en vez de "mod":** reinicia BeamNG y revisa que el mod `g923leds` esté activo en el Mod Manager.
- **No se pueden encender LEDs sueltos (por ejemplo, solo los azules):** el SDK de Logitech solo permite llenarlos en orden.

## Cómo funciona

- `beamng_mod/lua/vehicle/protocols/g923leds.lua`: protocolo de vehículo de BeamNG que manda por UDP (127.0.0.1:4445, 60 Hz) las RPM, el corte (`revLimiterRPM`), el ralentí, el acelerador y el daño del auto que manejas.
- `leds_beamng.py`: recibe esos datos (o los de OutGauge) y llama a `LogiPlayLeds` del SDK de Logitech.

## Licencia

MIT. Este proyecto no está afiliado a Logitech ni a BeamNG GmbH.
