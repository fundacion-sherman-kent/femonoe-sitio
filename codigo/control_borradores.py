# -*- coding: utf-8 -*-
"""FEMONOE · cuantas senales esperan analisis, y desde cuando.

**Por que existe.** El 30/12/2026 la direccion pidio resolver los pendientes. Al
contarlos aparecio esto: **la ultima alerta publicada era del 9 de diciembre**, y
habia **dieciseis borradores** esperando. Veintiun dias sin publicar una sola
alerta en una plataforma de alerta temprana, y nada lo decia.

Peor: la portada mostraba *0 alertas vigentes*. Es cierto —ninguna esta abierta—
pero se lee como que la region esta tranquila, y lo que pasaba era que la casa
habia dejado de analizar. **El cero de una cosa no se distingue del cero de la
otra si nadie los separa.**

**Por que no lo vio ningun control.** Los que habia miran lo que SE PUBLICA:
que no quede Markdown crudo, que no se cuele un reservado, que las alertas
cumplan su contrato, que el castellano lleve sus tildes. Ninguno mira lo que NO
se publica. Un borrador parado no rompe nada: simplemente no aparece, y una
ausencia no dispara un control que solo examina presencias. Es la leccion L-15
otra vez —*un paso autorizado a fallar necesita un detector de su propia
ausencia*— y esta vez el paso autorizado a fallar es el panel de analistas, que
a proposito no corre solo: **se automatiza el proceso, nunca el juicio**.

**Que mide.** Dos cosas, y las dos son cuentas, no opiniones:

  · cuantos dias pasaron desde la ultima alerta publicada;
  · cuantos borradores esperan el panel, y cuanto hace que esperan.

Un borrador sin panel se reconoce porque su juicio dice `COMPLETAR`: el molde lo
escribe asi y el analista lo reemplaza. `panel.indicadores` en nulo lo confirma.

**Que NO hace.** No corre el panel ni completa nada: eso es juicio y tiene dueño.
No frena la corrida —un borrador parado no ensucia lo publicado, y frenar la
publicacion por algo que no esta en ella seria apagar la luz por no barrer—.
Avisa, con nombre y con dias, y escribe la cuenta donde la portada pueda
declararla.

Uso:
  python control_borradores.py          informa
  python control_borradores.py --json   la cuenta sola, para la portada
"""
import datetime
import json
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parent
ALERTAS = RAIZ / "alertas"

# A los cuantos dias un borrador parado deja de ser un pendiente y pasa a ser un
# problema. Veintiuno porque es lo que llevaba el mas viejo el dia que esto se
# escribio: el umbral sale del hecho, no de una cifra redonda elegida a gusto.
DIAS_INQUIETANTE = 21

DERIVADOS = ("-contexto.json", "-dictamen.json", "-indicadores.json",
             "-dictamen-1.json", "-evaluacion.json")


def _alertas():
    for ruta in sorted(ALERTAS.glob("*.json")):
        if ruta.name.endswith(DERIVADOS):
            continue
        try:
            yield ruta, json.loads(ruta.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue  # el contrato de alertas ya se encarga de los rotos


def _dias(desde, hoy):
    try:
        a = datetime.date(*map(int, str(desde).split("-")))
    except (TypeError, ValueError):
        return None
    return (hoy - a).days


def medir(hoy=None):
    """Devuelve la cuenta. Sin juicio: numeros y nombres."""
    hoy = hoy or datetime.date.today()
    esperando, publicadas = [], []
    for ruta, d in _alertas():
        if d.get("publicada"):
            publicadas.append(d["publicada"])
        if d.get("estado") != "borrador":
            continue
        juicio = d.get("juicio") or {}
        panel = d.get("panel") or {}
        sin_panel = (juicio.get("probabilidad") in (None, "", "COMPLETAR")
                     or panel.get("indicadores") in (None, ""))
        if sin_panel:
            esperando.append({
                "id": d.get("id") or ruta.stem,
                "iso3": d.get("iso3"),
                "pais": d.get("pais"),
                "nace": d.get("nace"),
                "dias": _dias(d.get("nace"), hoy),
            })
    esperando.sort(key=lambda x: x["dias"] if x["dias"] is not None else -1,
                   reverse=True)
    ultima = max(publicadas) if publicadas else None
    return {
        "fecha": hoy.isoformat(),
        "ultima_publicada": ultima,
        "dias_sin_publicar": _dias(ultima, hoy) if ultima else None,
        "esperando_panel": len(esperando),
        "mas_viejo_dias": esperando[0]["dias"] if esperando else 0,
        "detalle": esperando,
    }


def main():
    c = medir()
    if "--json" in sys.argv:
        print(json.dumps(c, ensure_ascii=False, indent=1))
        return 0

    print("Senales esperando analisis")
    if c["ultima_publicada"]:
        print(f"  ultima alerta publicada: {c['ultima_publicada']} "
              f"— hace {c['dias_sin_publicar']} dia(s)")
    else:
        print("  todavia no se publico ninguna alerta.")

    if not c["esperando_panel"]:
        print("  no hay borradores esperando el panel.")
        return 0

    print(f"  borradores sin panel: {c['esperando_panel']}"
          f" — el mas viejo espera hace {c['mas_viejo_dias']} dia(s)")
    for b in c["detalle"]:
        marca = "  <-- pasa de los %d dias" % DIAS_INQUIETANTE \
            if (b["dias"] or 0) >= DIAS_INQUIETANTE else ""
        print(f"     {b['dias']:>3} dias  {b['id']:<22} {b['pais'] or ''}{marca}")

    # No frena la corrida: un borrador parado no ensucia lo publicado. Lo dice,
    # y con esto la portada puede declarar la espera en vez de mostrar un cero
    # que se lee como calma.
    if c["mas_viejo_dias"] >= DIAS_INQUIETANTE:
        print()
        print(f"  ATENCION: hay senal detectada hace mas de {DIAS_INQUIETANTE} "
              f"dias que todavia no tiene juicio. El panel no corre solo —es "
              f"juicio, y lo corre la casa—, pero una plataforma de alerta "
              f"temprana que no publica deja de ser temprana.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
