# -*- coding: utf-8 -*-
"""Buzón de FEMÓNOE · lo que las personas reenvían al bot de Telegram.

Es la vía para WhatsApp y las redes que no se pueden leer con un programa: una
persona ve algo, lo reenvía al bot, y este colector lo recoge con fecha y enlace.
Usa la API oficial de bots de Telegram, que permite exactamente esto. Sin tokens.

Telegram guarda los mensajes pendientes de un bot sólo 24 horas: por eso este
colector corre cada cuatro horas, en su propio robot (buzon.yml).

Sólo entra lo que mandan los remitentes autorizados (buzon.json). Lo de un
remitente desconocido queda aparte, sin clasificar, hasta que la dirección lo
autorice: así nadie puede llenar FEMÓNOE de basura con sólo encontrar el bot."""
import hashlib
import hmac
import json
import os
import re
import sys
import urllib.parse
from datetime import datetime, timezone

from comun import RAIZ, pedir_json

sys.path.insert(0, os.path.dirname(__file__))
from redes import MENSAJES, _clasificar  # noqa: E402

CONF = RAIZ / "buzon.json"


# ———————————————————————————————————————————————————————————————————————
# ALTA POR PALABRA CONVENIDA
#
# Quién puede escribirle al buzón es un JUICIO de la dirección, y por eso no se
# automatiza: lo que se automatiza es el TRÁMITE. La dirección le manda al bot
# «#alta <palabra>»; si la palabra coincide con el secreto BUZON_PALABRA, el
# remitente queda autorizado solo y el bot se lo contesta. Saber la palabra ES
# la autorización, de modo que el día que entre una autoridad nueva o cambie de
# teléfono no hace falta tocar ningún secreto.
#
# POR QUÉ UN ARCHIVO DE LÍNEAS Y NO UN JSON. `.gitattributes` marca
# `datos/**/*.json` como `merge=ours`, así que dos altas simultáneas perderían
# una EN SILENCIO. Un archivo de líneas se agrega en vez de reescribirse.
#
# POR QUÉ LOS NÚMEROS DE TELEGRAM SÍ SE VERSIONAN. Son identificadores internos
# de la aplicación, no teléfonos: no identifican a una persona fuera de
# Telegram. Los teléfonos de WhatsApp siguen en el secreto, y a mano.

def _huella(valor):
    """Huella de un identificador que NO puede entrar a un depósito público.

    En Telegram el remitente es un número interno de la aplicación y se guarda
    tal cual. En WhatsApp **es un teléfono**, así que se guarda su huella y
    nunca el número.

    Va con sal secreta y no sin ella: un teléfono tiene diez dígitos, de modo
    que una huella sin sal se revierte probando los diez mil millones en un
    rato. La sal vive en el secreto BUZON_SAL, que no la carga la dirección: la
    genera el robot, porque no es credencial de nadie.

    **SI FALTA LA SAL, NO HAY HUELLA Y NO HAY ALTA.** Devolver algo igual para
    todos abriría el buzón a cualquiera: es la misma trampa del secreto vacío
    que esta casa pagó tres veces el 29/12/2026. Lección L-15.
    """
    sal = os.environ.get("BUZON_SAL", "")
    if not sal:
        return None
    return hmac.new(sal.encode("utf-8"), str(valor).encode("utf-8"),
                    hashlib.sha256).hexdigest()[:32]

ALTAS = RAIZ / "datos" / "buzon_altas.jsonl"
ALTA = re.compile(r"^\s*#alta\s+(\S.*?)\s*$", re.IGNORECASE)


def _autorizados_por_alta(canal="telegram"):
    """Los que se dieron de alta en ese canal, en orden, con las bajas aplicadas.

    En Telegram la clave del registro es `id`, el número interno; en WhatsApp es
    `huella`, porque el identificador es un teléfono y no se guarda.
    """
    campo = "id" if canal == "telegram" else "huella"
    vivos = set()
    if not ALTAS.exists():
        return vivos
    for linea in ALTAS.read_text(encoding="utf-8").splitlines():
        if not linea.strip():
            continue
        try:
            r = json.loads(linea)
        except ValueError:  # una línea rota no puede tirar abajo el registro entero
            print("  buzon_altas: una línea no es JSON válido; se saltea")
            continue
        if r.get("canal", "telegram") != canal:
            continue
        if r.get("accion") == "baja":
            vivos.discard(r.get(campo))
        elif r.get(campo) is not None:
            vivos.add(r[campo])
    return vivos


def _avisar(token, a_quien, texto):
    """Le contesta al que escribió. Que falle el aviso no invalida el alta."""
    try:
        pedir_json("https://api.telegram.org/bot%s/sendMessage?chat_id=%s&text=%s"
                   % (token, a_quien, urllib.parse.quote(texto)), segundos=20)
        return True
    except Exception as e:
        print("  el alta quedó hecha, pero no se pudo avisar al remitente: %s" % e)
        return False


def _dar_alta(token, remitente, dicha, canal="telegram"):
    """Devuelve True si la palabra coincide y el remitente queda autorizado.

    **EL SECRETO VACÍO SIGNIFICA CERRADO.** Si BUZON_PALABRA no está cargada, el
    alta no funciona para nadie. Lo contrario —que la falta de secreto abriera
    el buzón— es el modo de falla que esta casa pagó tres veces en un día:
    lección L-15.
    """
    esperada = os.environ.get("BUZON_PALABRA", "")
    if not esperada:
        print("  alguien pidió el alta y BUZON_PALABRA no está cargada: NO se autoriza a nadie.")
        return False
    # Comparación en tiempo constante: una comparación normal filtra, por lo que
    # tarda, cuántos caracteres acertó quien prueba al azar.
    if not hmac.compare_digest(dicha, esperada):
        return False
    registro = {"canal": canal,
                "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "por": "palabra convenida"}
    if canal == "telegram":
        registro["id"] = remitente
    else:
        registro["huella"] = _huella(remitente)
        if not registro["huella"]:
            print("  alguien pidió el alta por WhatsApp y falta BUZON_SAL: NO se autoriza a nadie.")
            return False
    ALTAS.parent.mkdir(parents=True, exist_ok=True)
    with ALTAS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")
    if canal == "telegram":  # el receptor de WhatsApp sólo recibe: no puede contestar
        _avisar(token, remitente, "Queda dado de alta en el buzón de FEMÓNOE. "
                                  "Lo que reenvíe desde ahora entra al archivo con fecha y enlace.")
    return True

def remitentes():
    """Quiénes pueden escribirle al buzón.

    Se lee del secreto BUZON_REMITENTES —un JSON igual al que tenía
    `buzon.json`— y, si no está, del archivo local. **El archivo no se versiona**:
    guarda números de teléfono, y el depósito va a ser público. Es protección de
    fuente, no un recorte de la recolección: entra exactamente lo mismo que antes.
    """
    crudo = os.environ.get("BUZON_REMITENTES")
    if crudo:
        try:
            return json.loads(crudo)
        except ValueError:
            print("BUZON_REMITENTES no es un JSON válido; se ignora")
    archivo = RAIZ / "buzon.json"
    if archivo.exists():
        return json.loads(archivo.read_text(encoding="utf-8"))
    return {"remitentes": [], "whatsapp": []}

ESTADO = RAIZ / "datos" / "buzon_estado.json"
PENDIENTES = RAIZ / "datos" / "buzon_pendientes.jsonl"


def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:  # hasta que la dirección cree el bot, no hay nada que leer: no es una falla
        print("Buzón: todavía no está cargado el secreto TELEGRAM_BOT_TOKEN")
        return
    # **ESTO LEIA EL ARCHIVO Y NO EL SECRETO, Y EL BUZON ESTUVO CAIDO.** Arriba
    # vive remitentes(), que toma BUZON_REMITENTES del entorno y cae al archivo
    # local solo si el secreto no esta. Esta linea la salteaba y leia CONF
    # directo; como buzon.json no se versiona, en GitHub no existe, y buzon.py
    # se estrellaba con FileNotFoundError en cada corrida. El paso lleva
    # continue-on-error, asi que el flujo salia VERDE y el canal por el que la
    # direccion le habla a la plataforma no recibia nada. Hallado el 29/12/2026
    # leyendo el registro de una corrida en verde. Leccion L-15.
    autorizados = set(remitentes().get("remitentes", [])) | _autorizados_por_alta()
    estado = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {"offset": 0}
    datos = pedir_json(f"https://api.telegram.org/bot{token}/getUpdates?timeout=0&offset={estado['offset']}",
                       segundos=60)
    MENSAJES.mkdir(parents=True, exist_ok=True)
    hoy = datetime.now(timezone.utc).date()
    entraron = aparte = altas = intentos = 0
    sin_permiso = set()
    for u in datos.get("result", []):
        estado["offset"] = u["update_id"] + 1
        m = u.get("message") or {}
        remitente = (m.get("from") or {}).get("id")
        texto = m.get("text") or m.get("caption") or ""
        if not texto:
            continue
        # **EL PEDIDO DE ALTA SE ATIENDE ANTES Y NO SE GUARDA NUNCA**, ni en el
        # archivo ni entre los pendientes, porque el mensaje lleva la palabra
        # convenida adentro. Se mira incluso para quien ya está autorizado: si
        # no, su palabra terminaría versionada en datos/mensajes.
        pedido = ALTA.match(texto)
        if pedido:
            intentos += 1
            if remitente in autorizados:
                _avisar(token, remitente, "Ya estaba dado de alta en el buzón de FEMÓNOE.")
            elif _dar_alta(token, remitente, pedido.group(1)):
                autorizados.add(remitente)
                altas += 1
            continue

        registro = {
            "fuente": "buzon",
            "cuenta": ("reenvio-" + m["forward_origin"].get("type", "")) if m.get("forward_origin") else "directo",
            "fecha": datetime.fromtimestamp(m.get("date", 0), timezone.utc).isoformat(),
            "texto": texto[:600],
            "enlace": (re.search(r"https?://\S+", texto) or [f"telegram-buzon-{u['update_id']}"])[0],
            "iso3_fuente": (re.search(r"#([A-Z]{3})\b", texto) or [None, "REG"])[1],
        }
        if remitente not in autorizados:
            registro["remitente"] = remitente
            with PENDIENTES.open("a", encoding="utf-8") as f:
                f.write(json.dumps(registro, ensure_ascii=False) + "\n")
            sin_permiso.add(remitente)
            aparte += 1
            continue
        _clasificar(registro)
        with (MENSAJES / f"{hoy}.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        entraron += 1
    ESTADO.write_text(json.dumps(estado), encoding="utf-8")
    # **CONFIRMARLE A TELEGRAM HASTA DONDE SE LEYO, Y NO SOLO ANOTARLO ACA.**
    # Telegram borra un mensaje pendiente recien cuando se le vuelve a pedir con
    # un offset mayor. Este colector hacia UNA sola llamada por corrida, de modo
    # que no confirmaba nada; y `datos/buzon_estado.json` NO se versiona —guarda
    # la marca de avance y vive solo en la maquina de la corrida—, de modo que
    # en GitHub cada corrida empieza sin marca. Resultado:
    # cada corrida volvia a leer la misma ventana de 24 horas y **lo reenviado
    # se habria guardado hasta seis veces**, una por corrida.
    #
    # No habia duplicados porque el buzon nunca llego a incorporar nada: estuvo
    # caido. Medido el 29/12/2026 sobre el archivo entero: cero aportes de
    # buzon en 92 dias. Se arregla ahora, antes de que el canal se use.
    #
    # La defensa es ESTA y no versionar la marca: el archivo de estado se queda
    # donde esta. Confirmarle a Telegram alcanza, y no obliga a sacar de los
    # ignorados un archivo de la carpeta de datos.
    if datos.get("result"):
        try:
            pedir_json(f"https://api.telegram.org/bot{token}/getUpdates"
                       f"?timeout=0&offset={estado['offset']}&limit=1", segundos=20)
        except Exception as e:
            print(f"  no se pudo confirmarle a Telegram hasta donde se leyo: {e}")
            print("  OJO: si esto se repite, lo que entre se va a guardar repetido.")
    print(f"Buzón: {entraron} aportes incorporados, {aparte} de remitentes sin autorizar (quedan aparte)")
    if altas or intentos:
        print(f"  altas por palabra convenida: {altas} de {intentos} pedidos")
    if sin_permiso:
        # Se nombran para que la dirección pueda rehacer la lista sin abrir un
        # archivo: el número que aparece acá es el que va en BUZON_REMITENTES.
        print("  Escribieron sin estar en la lista: " + ", ".join(str(x) for x in sorted(sin_permiso)))
    if not autorizados:
        print("  LA LISTA DE REMITENTES ESTÁ VACÍA: nada de lo que entre se incorpora. "
              "Se carga BUZON_REMITENTES con los números de arriba.")


if __name__ == "__main__":
    main()
