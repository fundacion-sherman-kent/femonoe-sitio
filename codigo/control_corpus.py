#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Control del corpus — que ninguna alerta resuelva sobre un dia que nadie leyo.

POR QUE EXISTE. El 30/12/2026 el decimo hombre de `2026-12-09-BRA-S` encontro que
al corpus le faltaban el 27 y el 28 de diciembre, dentro de la ventana de una
alerta viva. La Oficina acepto la objecion mirando el listado de la carpeta. Al
verificarla descubrio dos cosas:

  1. No faltaban. Las 4.167 piezas publicadas esos dos dias estaban guardadas
     dentro de `datos/mensajes/2026-12-29.jsonl`, porque **el nombre del archivo
     es el dia en que corrio el colector, no la fecha de la pieza**. La corrida
     del 29 levanto el atraso y lo guardo bajo su propia fecha.
  2. Pero el 27 y el 28 no hubo corrida, y eso no lo aviso nadie. El hueco lo
     dejo la mudanza del archivo de mensajes al deposito privado, y se descubrio
     tres semanas despues y de casualidad, en un dictamen.

Es la leccion L-15 —un paso autorizado a fallar necesita un detector de su propia
ausencia— aplicada al paso que trae el archivo, que en la diaria es
`continue-on-error` a proposito: perder OONI, IODA, ACLED y Cloudflare por un
tropiezo de red seria peor. Esa decision esta bien y no se toca. Lo que faltaba
era el detector.

LA DISTINCION QUE ESTE CONTROL EXISTE PARA HACER, y que la Oficina no hizo:

  completo    corrio el colector ese dia Y el corpus tiene piezas con esa fecha
  recuperado  NO corrio, pero una corrida posterior guardo piezas con esa fecha
  hueco       NO corrio y NADIE guardo piezas con esa fecha: el dia no se leyo
  mudo        corrio y no trajo ni una pieza fechada ese dia

**Un dia `recuperado` no es un hueco.** Confundirlos es el error que este archivo
viene a impedir: mirar el indice en vez del contenido. Un dia `hueco` dentro de la
ventana de una alerta viva si lo es, porque esa alerta va a resolver NO OCURRIDO
por el silencio de una fuente que no hablo, que es la trampa que mato a
2026-11-11-BLZ-S y que la casa ya pago dos veces.

QUE SIGNIFICA QUE SALGA 1, Y DONDE DEBERIA CORTAR. Sale 1 solo cuando un dia sin
leer cae dentro de la ventana de una alerta que todavia puede resolver; todo lo
demas lo informa y sale 0. Pero conviene ser exacto sobre que corta ese 1: EN LA
DIARIA NO CORTA NADA, y es deliberado. La falla que importa no ocurre al publicar
sino AL RESOLVER —cuando una alerta cierra NO OCURRIDO sobre un dia que nadie
miro—, de modo que frenar la publicacion no la evitaria y ademas dejaria el sitio
sin actualizar, que es la leccion L-11. Ahi el 1 solo pinta el paso de rojo, que
es lo que faltaba: que el hueco se vea el dia que pasa y no tres semanas despues.

QUEDA PENDIENTE, Y SE DICE PARA QUE NO SE OLVIDE: el lugar donde este 1 deberia
cortar de verdad es `alerta.py` al vencer y al curar, que es el unico punto por
donde una alerta resuelve. Mientras eso no este, este control avisa pero no
impide; quien resuelva tiene que mirarlo. Un control que avisa y no impide es
mejor que ninguno y peor que el que corresponde.

Y NO LLEVA UMBRAL. No hay cifra que elegir: un dia se leyo o no se leyo. Es la
diferencia con `control_tildes.py`, que necesito medir la mediana de la casa para
saber donde poner el piso. Donde no hace falta un numero, no se inventa uno.

Uso:
    python control_corpus.py            # ultimos 30 dias
    python control_corpus.py 60         # ultimos 60
    python control_corpus.py --json     # para que la portada declare el hueco
"""

import datetime
import json
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parent
ALERTAS = RAIZ / "alertas"
MENSAJES = RAIZ / "datos" / "mensajes"

# Cuantos dias hacia atras se miran por defecto. Treinta porque la ventana mas
# larga que la casa escribio hasta hoy es de veintiun dias y el archivo que trae
# la diaria guarda noventa y dos: treinta cubre toda ventana viva con margen, y
# no paga por leer noventa.
DIAS = 30

DERIVADOS = ("-contexto.json", "-dictamen.json", "-indicadores.json",
             "-dictamen-1.json", "-evaluacion.json")

# Alertas que ya no pueden resolver: un hueco en su ventana no cambia nada.
CERRADAS = ("vencida", "descartada")

# La fecha se saca con expresion regular y no con json.loads a proposito: son
# ~280 MB y medio millon de lineas, y parsear cada una entera para leer un campo
# cuesta minutos. Se toma la PRIMERA coincidencia de la linea, que es el campo
# —va primero en el registro que escribe `colectores/redes.py`—; un texto que
# contuviera la misma forma mas adelante no la desplaza.
FECHA = re.compile(rb'"fecha":\s*"(\d{4}-\d{2}-\d{2})')


def _alertas():
    for ruta in sorted(ALERTAS.glob("*.json")):
        if ruta.name.endswith(DERIVADOS):
            continue
        try:
            yield ruta, json.loads(ruta.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue  # el contrato de alertas ya se encarga de los rotos


def _fecha(valor):
    try:
        return datetime.date(*map(int, str(valor)[:10].split("-")))
    except (TypeError, ValueError):
        return None


def ventanas_vivas(hoy):
    """Ventana de cada alerta que todavia puede resolver.

    El arranque sale del identificador —`AAAA-MM-DD-ISO3-X`— y el cierre de
    `vence`. Es un sobreconjunto de la ventana real, porque el criterio suele
    abrirla despues del nacimiento: el control marca de mas y nunca de menos,
    que es el lado correcto para equivocarse.
    """
    vivas = []
    for ruta, d in _alertas():
        if (d.get("estado") or "") in CERRADAS:
            continue
        nace = _fecha(ruta.stem)
        vence = _fecha((d.get("juicio") or {}).get("vence"))
        if not nace or not vence or vence < nace:
            continue
        vivas.append((ruta.stem, nace, vence, d.get("estado")))
    return vivas


def sin_leer_en(nace, vence, hoy=None):
    """Dias de la ventana de UNA alerta que nadie leyo.

    Es lo que `alerta.py` necesita para no cerrar NO OCURRIDO sobre un dia que
    nadie miro. Solo puede juzgar hasta hoy: un dia de la ventana que todavia no
    llego no esta sin leer, esta sin ocurrir.

    DEVUELVE DOS COSAS Y LAS DOS IMPORTAN: `(dias, medible)`. Cuando `medible`
    es False no se pudo mirar el corpus, que NO es lo mismo que que no haya
    huecos. Quien llama tiene que distinguirlos: tratar «no pude mirar» como
    «esta todo bien» es exactamente la falla muda que la casa anoto dos veces,
    en L-11 y en L-12, y la que hace cara una ausencia.
    """
    hoy = hoy or datetime.date.today()
    if vence > hoy:
        vence = hoy
    if vence < nace:
        return [], True          # la ventana todavia no empezo: nada que leer
    span = (hoy - nace).days + 1
    c = medir(hoy=hoy, dias=span)
    if not c.get("medible"):
        return [], False
    nace_iso, vence_iso = nace.isoformat(), vence.isoformat()
    return [h for h in c["huecos"] if nace_iso <= h <= vence_iso], True


def medir(hoy=None, dias=DIAS):
    """Devuelve el estado de cada dia. Sin juicio: nombres y numeros."""
    hoy = hoy or datetime.date.today()
    desde = hoy - datetime.timedelta(days=dias - 1)
    esperados = [desde + datetime.timedelta(days=k) for k in range(dias)]

    if not MENSAJES.is_dir():
        return {"medible": False, "motivo": "no hay carpeta de mensajes"}
    archivos = sorted(MENSAJES.glob("*.jsonl"))
    if not archivos:
        return {"medible": False, "motivo": "la carpeta de mensajes esta vacia"}

    # TENER LA CARPETA LLENA NO ES TENER EL ARCHIVO. Desde la mudanza del
    # 29/12/2026 el archivo de mensajes vive en el deposito privado y lo trae
    # `herramientas/archivo_traer.sh` al empezar cada flujo que lo necesita. La
    # copia que queda en disco DESPUES de una corrida no se borra, y al dia
    # siguiente sigue ahi, completa y vieja.
    #
    # EL 31/12/2026 ESO HIZO QUE ESTE CONTROL DIERA ALTO SOBRE CUATRO ALERTAS
    # VIVAS por un dia que no faltaba. Y no se podia notar de las dos maneras
    # obvias: la copia congelada tenia los 92 dias completos, de modo que
    # contarlos no distingue; y mirar la fecha del ultimo dia confunde «no se
    # trajo» con «se trajo y la recoleccion esta atrasada», que son estados
    # opuestos -el segundo es un hueco real y hacerlo callar seria apagar
    # justamente la alarma que este archivo existe para dar-.
    #
    # Por eso no se deduce: se exige la constancia que el traer deja.
    sello = MENSAJES / ".traido"
    if not sello.is_file():
        return {"medible": False,
                "motivo": ("el archivo de mensajes no fue traido en esta corrida: "
                           "lo que hay en disco es una copia que puede estar "
                           "congelada, aunque parezca completa")}
    try:
        dicho = sello.read_text(encoding="utf-8").strip()
    except OSError:
        dicho = ""
    m = re.search(r"traido=(\d{4}-\d{2}-\d{2})", dicho)
    if not m:
        return {"medible": False,
                "motivo": "la constancia del archivo no dice cuando se trajo"}
    dia_sello = m.group(1)
    if dia_sello != hoy.isoformat():
        return {"medible": False,
                "motivo": (f"el archivo se trajo el {dia_sello} y hoy es "
                           f"{hoy.isoformat()}: lo que hay en disco es de "
                           "aquella corrida, no de esta")}

    # Una pieza fechada el dia D solo puede estar en un archivo de D en adelante:
    # no se recolecta antes de que se publique. Por eso alcanza con leer desde el
    # primer dia esperado, y no los noventa y dos.
    con_fecha = {}
    for ruta in archivos:
        nombre = _fecha(ruta.stem)
        if nombre and nombre < desde:
            continue
        try:
            with ruta.open("rb") as f:
                for linea in f:
                    m = FECHA.search(linea)
                    if m:
                        clave = m.group(1).decode()
                        con_fecha[clave] = con_fecha.get(clave, 0) + 1
        except OSError:
            continue

    dias_sin_corrida = {r.stem for r in archivos}
    detalle = []
    for d in esperados:
        iso = d.isoformat()
        corrio = iso in dias_sin_corrida
        piezas = con_fecha.get(iso, 0)
        if corrio and piezas:
            estado = "completo"
        elif corrio:
            estado = "mudo"
        elif piezas:
            estado = "recuperado"
        else:
            estado = "hueco"
        detalle.append({"dia": iso, "estado": estado,
                        "corrio_el_colector": corrio, "piezas_con_esa_fecha": piezas})

    # El dia de hoy casi siempre esta a medio escribir: la diaria corre y recien
    # entonces aparece su archivo. Contarlo como hueco seria avisar de algo que
    # todavia esta pasando, y un aviso que grita por lo normal deja de leerse.
    # Se informa aparte y no frena.
    todos = [x["dia"] for x in detalle if x["estado"] == "hueco"]
    hoy_iso = hoy.isoformat()
    sin_cerrar = hoy_iso if hoy_iso in todos else None
    huecos_firmes = [h for h in todos if h != hoy_iso]
    huecos = huecos_firmes

    comprometidas = []
    for ident, nace, vence, estado in ventanas_vivas(hoy):
        dentro = [h for h in huecos_firmes
                  if nace.isoformat() <= h <= vence.isoformat()]
        if dentro:
            comprometidas.append({"alerta": ident, "estado": estado,
                                  "ventana": f"{nace} a {vence}",
                                  "dias_sin_leer": dentro})

    return {
        "medible": True,
        "desde": desde.isoformat(), "hasta": hoy.isoformat(),
        "completos": sum(1 for x in detalle if x["estado"] == "completo"),
        "recuperados": [x["dia"] for x in detalle if x["estado"] == "recuperado"],
        "mudos": [x["dia"] for x in detalle if x["estado"] == "mudo"],
        "huecos": huecos,
        "dia_sin_cerrar": sin_cerrar,
        "alertas_comprometidas": comprometidas,
        "detalle": detalle,
    }


def main():
    dias = DIAS
    for a in sys.argv[1:]:
        if a.isdigit():
            dias = int(a)
    c = medir(dias=dias)

    if "--json" in sys.argv:
        print(json.dumps(c, ensure_ascii=False, indent=1))
        return 1 if c.get("alertas_comprometidas") else 0

    if not c["medible"]:
        # NO FRENA ACA, y conviene decir por que. En este deposito el archivo de
        # mensajes vive afuera desde el 29/12/2026, y en la diaria el paso que lo
        # trae ya avisa en voz alta cuando no llega. Frenar tambien aca seria
        # avisar dos veces de lo mismo y dejar la corrida sin OONI, IODA, ACLED
        # ni Cloudflare, que no tienen nada que ver con los mensajes.
        print(f"  NO SE PUEDE MEDIR EL CORPUS: {c['motivo']}.")
        print()
        print("  No se informa ningun dia sin leer, y eso NO quiere decir que no")
        print("  los haya: quiere decir que este control no esta en condiciones de")
        print("  saberlo. Un archivo que no se trajo se lee como archivo vacio, y")
        print("  un archivo vacio escribe ceros.")
        print()
        print("  Dentro de la diaria avisa antes el paso que trae el archivo. Si se")
        print("  corrio a mano, se arregla trayendolo:  sh herramientas/archivo_traer.sh")
        print("  -pide ARCHIVO_LLAVE-. Si despues de traerlo el ultimo dia sigue")
        print("  atrasado, entonces si la recoleccion esta atrasada de verdad.")
        return 0

    print(f"  corpus del {c['desde']} al {c['hasta']}: "
          f"{c['completos']} dias completos de {dias}")
    if c["recuperados"]:
        print(f"  recuperados por una corrida posterior ({len(c['recuperados'])}): "
              + ", ".join(c["recuperados"]))
        print("    no son huecos: el dia se leyo, solo que mas tarde.")
    if c["mudos"]:
        print(f"  corrio y no trajo nada de ese dia ({len(c['mudos'])}): "
              + ", ".join(c["mudos"]))
    if c.get("dia_sin_cerrar"):
        print(f"  hoy ({c['dia_sin_cerrar']}) todavia no tiene archivo: la diaria no corrio aun")
        print("    o escribio afuera. No cuenta como hueco hasta que el dia cierre.")
    if not c["huecos"]:
        print("  ningun dia cerrado quedo sin leer.")
    else:
        print(f"  SIN LEER ({len(c['huecos'])}): " + ", ".join(c["huecos"]))

    if not c["alertas_comprometidas"]:
        if c["huecos"]:
            print("  ninguno cae dentro de la ventana de una alerta viva.")
        return 0

    print()
    print("  ALTO. Hay dias sin leer dentro de la ventana de una alerta que")
    print("  todavia puede resolver. Esa alerta resolveria NO OCURRIDO por el")
    print("  silencio de una fuente que no hablo, que es lo que mato a")
    print("  2026-11-11-BLZ-S y lo que la casa ya pago dos veces.")
    for x in c["alertas_comprometidas"]:
        print(f"    {x['alerta']} · {x['estado']} · ventana {x['ventana']}")
        print(f"      sin leer: {', '.join(x['dias_sin_leer'])}")
    print()
    print("  Se arregla de una de dos maneras, y las dos son trabajo y no un")
    print("  interruptor: reponer esos dias en el corpus, o dejar escrito en el")
    print("  acta de cierre que no se leyeron y cerrar SIN EVIDENCIA. Lo que no")
    print("  se hace es resolver NO OCURRIDO sobre un dia que nadie miro.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
