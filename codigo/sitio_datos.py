"""Emite los datos vivos que consume la página rediseñada, sin leer HTML.

**POR QUÉ EXISTE ESTE ARCHIVO.** El prototipo del rediseño —aprobado por la
dirección el 28/12/2026— se armaba con un programa, `extraer.py`, que leía las
páginas YA ARMADAS para sacar de ahí los textos de cada alerta. Eso sirve para
mostrar una maqueta y no sirve en producción: la página pasaría a depender de
su propia salida anterior, de modo que un error de maquetado se copiaría a sí
mismo y nadie podría decir de dónde salió un número. El propio frente de diseño
lo dejó escrito como lo primero a cambiar.

Acá se invierte: los datos salen de donde ya salen hoy —`tablero.py`,
`prospectiva.py`, `zonas.py` y los expedientes de alerta— y la página los
recibe servidos.

**EL REPARTO, QUE ES LO QUE HAY QUE ENTENDER ANTES DE TOCAR ESTO.** El contrato
de la página tiene veinticinco claves y no son todas de la misma especie:

  DIECISIETE SON DATOS VIVOS y las emite este archivo. Cambian solas con cada
  corrida y nadie las escribe a mano: padron, series, regional, desde, ultimo,
  ventana, alertas, marcador, puntos, escala, lecturas, calendario, senales,
  hechos, zonas, fuentes_vivas, generado.

  SIETE SON PIEZAS DE DISEÑO y NO salen de acá: la geometría del mapa, las
  banderas en base64, los tres logos, las preguntas frecuentes y la ficha de la
  fuente de corredores. El texto del método era la octava y dejó de serlo el
  29/12/2026: no es obra de diseño, es medición de la Oficina, y congelado se
  desfasaba de la página viva. Viajan con la página
  porque son obra del frente de diseño, no medición de la Oficina. Se las
  toma de `sitio-piezas.json`, que el diseño entrega una vez y que este
  archivo NO pisa nunca.

Mezclar las dos especies fue lo que obligó a leer HTML. Separarlas es el porte.

Uso:  python sitio_datos.py        -> escribe tablero/sitio-datos.json
      python sitio_datos.py --ver  -> lo imprime y no escribe nada
"""
import csv
import json
import sys
from datetime import date
from pathlib import Path

import tablero as t
import prospectiva as p
import metodo
import zonas as z
import calendario_castellano as cast
import alerta

RAIZ = Path(__file__).resolve().parent
SALIDA = RAIZ / "tablero" / "sitio-datos.json"
DIAS = 90


def _hay_filas(archivo, iso3, hasta, dias=DIAS):
    """Si la serie tiene alguna fila de ese Estado en la ventana.

    `tablero._serie` rellena los huecos con cero, de modo que por su salida no
    se distingue un dia medido en calma de un dia que nadie midio. Para saberlo
    hay que mirar el archivo.
    """
    f = RAIZ / "datos" / "series" / f"{archivo}.csv"
    if not f.exists():
        return False
    desde = (hasta.fromordinal(hasta.toordinal() - dias)).isoformat()
    tope = hasta.isoformat()
    with f.open(encoding="utf-8") as fh:
        for fila in csv.DictReader(fh):
            if fila.get("iso3") == iso3 and desde <= (fila.get("fecha") or "") <= tope:
                return True
    return False


def _series_y_regional(hasta):
    """Las series de cada Estado por eje, y la suma regional de los tres.

    La página dibuja noventa días. La mediana viaja al lado de los valores
    porque es lo que separa «subió» de «es un martes cualquiera», y si la
    calculara el navegador cada cliente podría obtener una distinta.
    """
    series = {e.get("iso3", e.get("iso")): {} for e in t.PADRON}
    regional, sin_medicion = {}, {}
    for eje, archivo, sigla in t.PULSO:
        suma = None
        for est in t.PADRON:
            iso = est["iso3"] if "iso3" in est else est["iso"]
            # `_serie` ya devuelve la lista de valores diarios, con los huecos
            # en cero: un dia sin dato es un dia sin novedad.
            valores = t._serie(archivo, iso, hasta, DIAS)
            if not _hay_filas(archivo, iso, hasta):
                # **UN CERO MEDIDO Y UN HUECO NO SON LO MISMO**, y es la unica
                # parte del porte donde la pagina se aparta del prototipo a
                # proposito: noventa ceros se dibujan igual que noventa dias de
                # calma acreditada.
                #
                # **PERO LA DISTINCION NO ES "VALOR CERO" SINO "SIN FILA", y
                # confundirlas fue un error de este mismo archivo.** En protesta
                # y en violencia un cero SI quiere decir medido y sin hechos: el
                # colector escribe la fila igual. En el panel de OONI un cero
                # quiere decir que el dia no llego a las treinta mediciones de
                # panel y la señal se callo a proposito (`MINIMO_DIARIO`), que es
                # otra cosa. Marcar por valor cero habria declarado "sin medicion"
                # a Bahamas en seguridad, donde lo que hay es calma acreditada.
                # Lo que de verdad dice que nadie midio es que no haya fila.
                sin_medicion.setdefault(iso, []).append(sigla)
                continue
            orden = sorted(valores)
            med = orden[len(orden) // 2] if orden else 0.0
            series.setdefault(iso, {})[sigla] = {"v": valores, "mediana": med}
            suma = valores if suma is None else [a + b for a, b in zip(suma, valores)]
        if suma is not None:
            regional[sigla] = suma
    return series, regional, sin_medicion


def _alertas(hoy):
    """Cada alerta con lo que la página muestra, incluido el disenso al lado.

    `voces` lleva al décimo hombre. La regla de la casa es que el disenso va al
    lado del juicio y no escondido en un anexo, de modo que si esta clave
    viniera vacía la página mostraría una alerta sin su contradictor, que es
    justo lo que la Fundación no publica.
    """
    # ORDEN ESTABLE. `tablero._alertas` ordena solo por fecha de nacimiento, de
    # modo que dos alertas del mismo dia salen en el orden en que el sistema de
    # archivos devolvio los expedientes: cambia entre maquinas y entre corridas.
    # La pagina numera y enlaza por posicion, asi que el identificador desempata.
    salida = []
    for a in sorted(t._alertas(), key=lambda x: (x["nace"], x["id"]), reverse=True):
        j = a.get("juicio") or {}
        r = a.get("resultado") or {}
        salida.append({
            "id": a["id"], "iso": a.get("iso3"), "pais": a.get("pais"),
            "eje": a.get("eje"), "estado": a.get("estado"),
            # **`COMPLETAR` ES ANDAMIO Y NO SALE A LA CALLE.** Estos cinco
            # campos iban crudos. Mientras la pagina solo mostraba alertas
            # publicadas y vencidas daba igual, porque ninguna llega ahi con el
            # marcador puesto. El 1/1/2027 entraron al sitio las dieciseis
            # descartadas -varias sin juicio escrito, que es justamente lo que
            # las descarto- y el control de marcas freno la publicacion con la
            # palabra COMPLETAR a la vista en la portada. Se pasa por la misma
            # funcion que usa `tablero.py` desde el 13/10/2026.
            #
            # Y EL HECHO NO QUEDA VACIO: cuando una descartada no tiene juicio,
            # la casa tiene una frase para eso -que el panel no propuso, o que
            # un analista ciego no encontro hecho publicable- y es la que ya
            # muestran las tarjetas y las fichas. Un vacio ahi dejaria al lector
            # sin saber que se habia descartado.
            "nace": a.get("nace"), "vence": t._o_falta(j.get("vence"), ""),
            "plazo": t._o_falta(j.get("plazo_dias"), ""),
            "prob": t._o_falta(j.get("probabilidad"), ""),
            "conf": t._o_falta(j.get("confianza"), ""),
            "hecho": (t._o_falta(j.get("hecho_anunciado"), "")
                      or (t._titular_sin_juicio(a)
                          if a.get("estado") == "descartada" else "")),
            # **"VENCIDA" QUIERE DECIR QUE EL PLAZO SE CUMPLIO Y ESPERA
            # VEREDICTO, NO QUE ESTE CERRADA, y confundirlo fue un error de
            # este archivo que la pagina mostro con toda fidelidad.** En la
            # casa `estado == "vencida"` significa lo contrario: ya juzgada. Una
            # alerta cuyo plazo se cumplio y que nadie dictamino sigue en
            # `publicada`, porque el estado lo cambia el veredicto de la
            # direccion. Traducir un estado por el otro puso a Venezuela y a
            # Colombia -cerradas, con su resultado a la vista- en el apartado de
            # las que esperan, y dejo afuera a Panama y Guatemala, que son las
            # que de verdad esperan desde el 23/12. Lo resuelve la funcion de la
            # casa, que ademas es la que alimenta el contrato publico que lee
            # Ysyry: vigente es una fecha, no un estado.
            "vencida": t._vencio_el_plazo(a, hoy),
            # Cadena vacia y no None: la pagina distingue por verdadero o falso.
            "resultado": r.get("valor") or "", "leyenda": r.get("leyenda") or "",
            "fuente_unica": bool((a.get("senal") or {}).get("fuente_unica")),
            "voces": a.get("disenso") or a.get("voces") or [],
            # **LAS MARCAS DE MARKDOWN SE CONVIERTEN ACA, COMO EN LA PAGINA
            # PUBLICADA.** La Oficina redacta los fundamentos con `**` porque
            # asi se escribe en el expediente. `tablero.py` los pasa por
            # `_negritas` en dieciseis lugares; este archivo no los pasaba por
            # ninguno, y la pagina nueva los imprime con innerHTML: medido el
            # 29/12/2026, 117 marcas crudas a la vista del lector, todas en
            # `fundamento` -«**El hecho no depende de la conducta del tribunal**»
            # encabezando el expediente de Brasil-. Es el defecto del 2/10/2026
            # otra vez, y esta vez multiplicado por seis.
            #
            # **Y EL CONTROL NO LO HABRIA FRENADO.** `control_marcas.py` saca los
            # `<script>` antes de buscar marcas, para no acusar al codigo de usar
            # asteriscos. En la pagina publicada eso alcanza porque el texto de
            # cada alerta vive en su propio HTML; en la pagina nueva TODO el
            # texto viaja dentro de un `<script>` de datos, de modo que el
            # control pasaba sin mirar nada. Se arreglo tambien alla: acá se
            # convierte, y allá se vigila que se haya convertido.
            #
            # Se usa la funcion de `tablero.py` y no una copia: el dia que una
            # de las dos cambie, que cambien las dos juntas. Ninguno de los dos
            # campos trae etiquetas HTML -comprobado sobre las nueve alertas-,
            # asi que escapar primero no rompe nada.
            # `_prosa` antes de `_negritas`: los titulos y las reglas de
            # Markdown son marcas de renglon entero y `_negritas` no las ve.
            "fundamento": (t._negritas(t._prosa(j["fundamento"]))
                           if t._o_falta(j.get("fundamento"), "") else None),
            "criterio": (t._negritas(t._prosa(j["criterio_de_resolucion"]))
                         if t._o_falta(j.get("criterio_de_resolucion"), "") else None),
        })
    return salida


def _hechos(hoy):
    """Los hechos acreditados de los ultimos siete dias, COMO DATO.

    `tablero._hechos_acreditados` devuelve HTML ya maquetado, que es lo que la
    portada publicada necesita y lo que una pagina nueva no puede usar: volver
    a sacarle los campos al HTML seria repetir el vicio que este archivo vino a
    terminar. Se leen los mismos expedientes de `hechos/`, con la misma ventana
    de siete dias, y se entregan los campos.
    """
    carpeta = RAIZ / "hechos"
    if not carpeta.exists():
        return []
    salida = []
    for f in sorted(carpeta.glob("*.json"), reverse=True):
        try:
            h = json.loads(f.read_text(encoding="utf-8"))
            if (hoy - date.fromisoformat(h["fecha"])).days <= 7:
                salida.append({k: h.get(k) for k in
                               ("fecha", "iso3", "pais", "eje", "clase",
                                "detalle", "fuente", "familias")})
        except (OSError, ValueError, KeyError):
            continue
    return salida


def armar(hoy=None):
    hoy = hoy or date.today()
    series, regional, sin_medicion = _series_y_regional(hoy)
    horizonte = p.horizonte(hoy)
    lecturas = {iso: {sigla: d["ejes"][eje]
                      for eje, _, sigla in t.PULSO if eje in d["ejes"]}
                for iso, d in horizonte["estados"].items()}
    alertas = _alertas(hoy)
    return {
        "generado": hoy.isoformat(),
        "desde": (hoy.fromordinal(hoy.toordinal() - DIAS + 1)).isoformat(),
        "ultimo": t._ultima_corrida() or hoy.isoformat(),
        "ventana": p.VENTANA,
        "padron": [{"iso": e.get("iso3", e.get("iso")), "iso2": e.get("iso2"),
                    "nombre": e.get("nombre"), "bloque": e.get("bloque")}
                   for e in t.PADRON],
        "series": series,
        "regional": regional,
        "sin_medicion": sin_medicion,
        # La ventana sobre la que se busco la fila, para que el texto que la
        # pagina muestra -"no hay mediciones en los ultimos N dias"- diga el
        # numero que de verdad se midio y no uno escrito a mano.
        "sin_medicion_dias": DIAS,
        "lecturas": lecturas,
        "alertas": alertas,
        "marcador": t._marcador([a for a in t._alertas()]),
        "escala": list(alerta.BANDAS),
        "puntos": dict(t.PUNTO_MEDIO),
        # `tablero._calendario` recorta a doce entradas porque la portada
        # publicada muestra doce. La pagina rediseñada muestra el ano entero,
        # asi que se toma la fuente sin recortar.
        #
        # Y pasa por `calendario_castellano`, porque lo que entregan Wikidata y
        # ElectionGuide viene en ingles y sin tildes: sin esto la portada
        # anuncia "2027 Argentine general election" y cita la "Constitucion
        # Politica de Colombia, articulo 138". No se corrige el archivo
        # `calendario.json` en si, que lo lee tambien la portada publicada y
        # saldria al aire en la proxima corrida sin que nadie lo haya visto.
        "calendario": cast.arreglar(p.calendario_por_delante(meses=12, hoy=hoy)),
        "senales": t._senales_recientes(),
        "hechos": _hechos(hoy),
        "zonas": z.zonas(),
        # **EL METODO SE PIDE, NO SE COPIA.** Hasta el 29/12/2026 esta clave
        # venia de `piezas.json` como un bloque de HTML congelado, y el motor
        # no lo recalculaba nunca: el dia que se midio, la copia y la pagina
        # viva coincidian en el 94,9 % y diferian justo en la fecha de
        # generacion. Ahora sale de `metodo.py`, que es de donde sale tambien
        # `metodo.html`: las dos paginas no pueden decir cosas distintas.
        "metodo": metodo.seccion(t.FUNDACION, t.PUNTO_MEDIO, t.BANDAS),
        "fuentes_vivas": t._estado_fuentes(),
    }


def main():
    datos = armar()
    # La fuente externa sigue entregando en ingles: una eleccion cargada el mes
    # que viene volveria a entrar sin traducir. Se canta, no se tapa.
    pendientes = cast.revisar(datos["calendario"])
    if pendientes:
        print(f"  AVISO: {len(pendientes)} textos del calendario sin traducir "
              f"o sin tilde. Entraron despues de la tabla y hay que agregarlos "
              f"a mano en calendario_castellano.py:")
        for clase, texto in pendientes[:6]:
            print(f"    [{clase}] {texto[:90]}")
    if "--ver" in sys.argv:
        for k, v in datos.items():
            n = len(v) if isinstance(v, (list, dict)) else v
            print(f"  {k:16} {type(v).__name__:6} {n}")
        return
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False,
                                 separators=(",", ":")), encoding="utf-8")
    print(f"{SALIDA.relative_to(RAIZ)}  {SALIDA.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
