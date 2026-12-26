# -*- coding: utf-8 -*-
"""Mide raices candidatas contra los titulares que el vocabulario ya descarto.

**Por que existe.** El 13/12/2026 el ex jefe de la Policia Real de Bahamas fue
detenido en Miami por cargos de narcotrafico, con mas de una decena de policias
y marinos bahamenos imputados en la misma causa. FEMONOE vigila la Oficina del
Primer Ministro y la policia de Bahamas, recibio los comunicados oficiales -el
mensaje a la nacion del primer ministro, la declaracion sobre las sanciones del
Tesoro de los Estados Unidos, los comisionados de la comision independiente- y
los descarto todos. El vocabulario de seguridad son actos de excepcion -toque de
queda, estado de emergencia, motin, cierre de frontera- y ninguna de esas
palabras aparece.

**Que mide.** `datos/vigia_descartados.jsonl` guarda lo que el vocabulario dejo
pasar de largo, y existe justamente para esto: el propio colector dice que es
"lo unico que muestra que se esta perdiendo el vocabulario". Son 460 titulares
reales de 21 Estados. Cada raiz candidata se prueba contra ese conjunto y se
informa QUE agarra, titular por titular, para que una persona lea si eso era un
hecho o no.

**Por que no se ensancha el vocabulario sin medir.** Ya costo dos falsos
positivos en seis dias. El 3/12/2026 "marcha de" coincidio dentro de "la marcha
DEL programa de abasto de agua" y abrio un borrador sobre una visita a una obra
de agua. Los terminos de policia de rutina se sacaron por la misma razon. Una
raiz que no se mide contra texto real es una apuesta, no una correccion.

**Lo que esto NO hace.** No toca el vocabulario ni la serie. Imprime y nada mas.
"""
import io
import json
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
DESCARTES = RAIZ / "datos" / "vigia_descartados.jsonl"

# Raices candidatas: la RESPUESTA INSTITUCIONAL a una crisis de integridad.
# No son hechos -una detencion la hace otro Estado- sino actos del propio
# Estado: su jefe de gobierno habla a la nacion, se crea una comision, se
# responde a sanciones extranjeras, se separa del cargo a un funcionario.
CANDIDATAS = {
    "en": ("national address", "address to the nation", "commission of inquiry",
           "commission of enquiry", "independent commission", "visa restrictions",
           "treasury department sanctions", "suspended from duty", "interdicted",
           "removed from office", "relieved of duty", "stood down"),
    "es": ("mensaje a la nacion", "cadena nacional", "comision investigadora",
           "comision independiente", "restricciones de visa", "separado del cargo",
           "suspension de funciones", "destitucion", "relevado del cargo"),
    "fr": ("adresse a la nation", "commission d'enquete", "commission independante",
           "destitution", "suspendu de ses fonctions", "releve de ses fonctions"),
}

# **"Sancion" NO entra en castellano, y no es un olvido.** En la lengua de la
# casa sancionar una ley es promulgarla: el calendario de Venezuela lleva
# escrito "plazo de sancion de las leyes de Presupuesto". Una raiz asi marcaria
# como crisis de integridad el tramite ordinario de un parlamento. En ingles
# "treasury department sanctions" va completa por la misma razon.
VETADAS = ("sancion", "sanciones", "sanctions")


def _plano(t):
    """Sin acentos y en minuscula: el cotejo del vocabulario es por subcadena."""
    return "".join(c for c in unicodedata.normalize("NFD", t.lower())
                   if unicodedata.category(c) != "Mn")


def main():
    if not DESCARTES.exists():
        sys.exit("No hay descartes que medir.")
    filas = [json.loads(l) for l in io.open(DESCARTES, encoding="utf-8") if l.strip()]
    print(f"Medido contra {len(filas)} titulares que el vocabulario ya descarto.\n")

    pegan = {}
    for r in filas:
        plano = _plano(r["titular"])
        for idioma, raices in CANDIDATAS.items():
            for raiz in raices:
                if _plano(raiz) in plano:
                    pegan.setdefault(raiz, []).append((r["iso3"], r["titular"]))

    if not pegan:
        print("Ninguna raiz candidata agarra nada. No hay nada que proponer.")
        return 0

    for raiz, casos in sorted(pegan.items(), key=lambda x: -len(x[1])):
        estados = sorted({i for i, _ in casos})
        print(f"«{raiz}» · {len(casos)} titulares · {', '.join(estados)}")
        for iso, t in casos:
            print(f"    {iso}  {t[:110]}")
        print()

    mudos = ("ATG", "BHS", "GUY", "KNA", "LCA", "NIC")
    rescatados = {i for casos in pegan.values() for i, _ in casos if i in mudos}
    print(f"De los seis Estados que no pueden abrir una alerta, estas raices "
          f"alcanzan a {len(rescatados)}: {', '.join(sorted(rescatados)) or 'ninguno'}")
    print(f"\nVetadas por polisemia, y no por olvido: {', '.join(VETADAS)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
