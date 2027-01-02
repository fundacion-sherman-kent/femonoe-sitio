# -*- coding: utf-8 -*-
"""**QUE NINGUNA ALERTA SALGA SIN SUS TILDES.**

**De donde sale este control.** El 30/12/2026 la direccion mando corregir
«cuatro defectos de ortografia» en la alerta de Guatemala. No eran cuatro: el
texto entero se habia escrito sin acentos. Medido contra las demas alertas de
la casa, que tienen entre 8 y 15,6 % de palabras con tilde, esa tenia 0,9 %.
Mil setecientas letras.

**Lo que esto dice de los controles que ya habia.** La alerta se publico, se
mantuvo publicada veintiocho dias, y paso por todos: el de marcas de Markdown
crudas, el del contrato de alertas, el de que no se cuele un dato reservado.
Ninguno mira como esta escrito el castellano. La lengua de la casa esta en el
CLAUDE.md -espanol rioplatense, norma de la RAE- y no habia nada que la
comprobara. Un estandar que nadie mide no es un estandar.

**Por que se mide la proporcion y no se corrige la ortografia.** Corregir
exige juicio: «prorroga» lleva tilde de sustantivo y no de verbo, «publico»
son tres palabras distintas, y un enlace con tilde deja de funcionar. Eso no
se automatiza. Lo que si se automatiza es DARSE CUENTA: un texto castellano
de varios miles de palabras con casi ningun acento esta mal escrito, y eso se
ve en una cuenta.

**El umbral sale de la casa, no de una opinion.** Se toma la mediana de las
alertas medidas y se frena por debajo del 45 % de esa mediana. Hoy: mediana
13,8 %, piso 6,2 %. La alerta legitima mas pobre tiene 8,0 %, asi que le
sobra un tercio de margen; las dos defectuosas tenian 0,9 y 1,2 %. Si el
estilo de la casa cambiara, el piso se mueve solo.

**Lo que NO hace sonar la alarma.** Los textos de menos de 200 palabras -una
ficha corta puede no tener ocasion de llevar tilde-, y el caso de no haber
suficientes alertas para sacar una mediana, que se canta y se sigue. Lo que
no falla solo en rojo no se sostiene, pero lo que ladra sin motivo tampoco.

    python control_tildes.py              # todas las alertas
    python control_tildes.py <ruta>…      # las que se le indiquen
"""
import glob
import json
import re
import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
MINIMO_PALABRAS = 200
PARTE_DE_LA_MEDIANA = 0.45
ACENTOS = "áéíóúüÁÉÍÓÚÜñÑ"
PALABRA = re.compile(r"[A-Za-zÁÉÍÓÚÜáéíóúüÑñ]{3,}")
ENLACE = re.compile(r"https?://\S+")


def _texto(ruta):
    """El castellano del archivo, sin enlaces ni claves de JSON."""
    crudo = ruta.read_text(encoding="utf-8")
    if ruta.suffix == ".json":
        try:
            dato = json.loads(crudo)
        except ValueError:
            return ""
        trozos = []

        def _bajar(v):
            if isinstance(v, str):
                trozos.append(v)
            elif isinstance(v, dict):
                for x in v.values():
                    _bajar(x)
            elif isinstance(v, list):
                for x in v:
                    _bajar(x)

        _bajar(dato)
        crudo = " ".join(trozos)
    return ENLACE.sub(" ", crudo)


def medir(ruta):
    palabras = PALABRA.findall(_texto(ruta))
    if len(palabras) < MINIMO_PALABRAS:
        return None
    con = sum(1 for p in palabras if any(c in ACENTOS for c in p))
    return 100 * con / len(palabras), len(palabras)


def revisar(rutas):
    medidas = []
    for r in rutas:
        m = medir(r)
        if m:
            medidas.append((m[0], m[1], r))
    if len(medidas) < 5:
        print(f"  sin base para comparar: solo {len(medidas)} texto(s) de "
              f"{MINIMO_PALABRAS} palabras o mas. No se juzga la ortografia.")
        return []
    mediana = statistics.median(v for v, _, _ in medidas)
    piso = mediana * PARTE_DE_LA_MEDIANA
    print(f"  {len(medidas)} textos medidos · mediana {mediana:.1f} % de "
          f"palabras con tilde · piso {piso:.1f} %")
    return [(v, n, r) for v, n, r in medidas if v < piso], mediana, piso


def main():
    if len(sys.argv) > 1:
        rutas = [Path(a) for a in sys.argv[1:]]
    else:
        rutas = [Path(p) for p in sorted(glob.glob(str(RAIZ / "alertas" / "*.json")))
                 if not p.endswith(("-contexto.json", "-indicadores.json"))]
    salida = revisar(rutas)
    if not salida:
        return 0
    flojas, mediana, piso = salida
    if not flojas:
        print("  todas las alertas estan escritas en castellano con sus tildes.")
        return 0
    print()
    print(f"  FRENADO: {len(flojas)} alerta(s) muy por debajo del castellano "
          "de la casa.")
    for v, n, r in sorted(flojas):
        falta = int(n * mediana / 100) - int(n * v / 100)
        print(f"    {v:5.1f} %  {r.name}  ({n} palabras · faltarian unas "
              f"{falta} con tilde)")
    print()
    print("  Las tildes NO se reponen solas: «prorroga» lleva tilde de")
    print("  sustantivo y no de verbo, y un enlace con tilde deja de andar.")
    print("  Hay que corregirlas a mano y volver a correr esto.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
