# Generación del mapa estático del SitRep con jerarquía cartográfica de servicios.
from pathlib import Path
import argparse
import math

import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle, Rectangle, Ellipse, PathPatch, Polygon
from matplotlib.path import Path as MplPath
from matplotlib.offsetbox import AnnotationBbox, DrawingArea, OffsetImage, HPacker, VPacker
from PIL import Image, ImageChops

# ============================================================
# CONFIGURACIÓN
# ============================================================
BASE = Path(__file__).resolve().parents[1]
RUTA_BASE = BASE / "data" / "base_maestra_elnino.csv"
RUTA_GPKG = BASE / "data" / "geografia" / "paises_americas.gpkg"
SALIDA_DIR = BASE / "outputs" / "mapas"
SALIDA_DIR.mkdir(parents=True, exist_ok=True)

# None = toma automáticamente el SitRep más reciente de la base.
SITREP_ID = None

RUTA_LOGO = BASE / "assets" / "ops_oms.png"
RUTA_LOGO_EN = BASE / "assets" / "PAHO_eng.png"

# ============================================================
# ESTILO OPS
# ============================================================
AZUL_OPS = "#004B87"
AZUL_LINEA = "#075594"
AZUL_MAR = "#D9EEF7"
AZUL_OCEANO = "#1592D2"
BLANCO = "#FFFFFF"
GRIS_BASE = "#CACACA"
GRIS_LEYENDA = "#BDBDBD"
TEXTO = "#003E78"
BORDE_PANEL = "#70B8E8"

COLORES_PRIORIDAD = {
    "Alta": "#D71920",
    "Media": "#FF8618",
    "Baja": "#F6C344",
}

COLORES_AMENAZA = {
    "agua": "#168BC9",
    "inundaciones": "#1576B8",
    "incendios": "#F36C21",
    "alimentos": "#F5A623",
    "arbovirosis": "#008877",
    "respiratorio": "#7851A9",
    "servicios": "#0067B1",
    "servicios_potencial": "#62B5E5",
}

ETIQUETAS_AMENAZA = {
    "agua": "Sequía / agua",
    "inundaciones": "Inundaciones / lluvias",
    "incendios": "Incendios / quemadas",
    "alimentos": "Inseguridad alimentaria",
    "arbovirosis": "Enfermedades vectoriales",
    "respiratorio": "Calidad del aire / riesgo respiratorio",
    "servicios": "Afectación de servicios de salud",
    "servicios_potencial": "Impacto potencial de servicios de salud",
}

# Traducciones de las etiquetas visibles; las claves de la base no cambian.
ETIQUETAS_AMENAZA_EN = {
    "agua": "Drought / water",
    "inundaciones": "Flooding / heavy rainfall",
    "incendios": "Wildfires / burning",
    "alimentos": "Food insecurity",
    "arbovirosis": "Vector-borne diseases",
    "respiratorio": "Air quality / respiratory risk",
    "servicios": "Health services affected",
    "servicios_potencial": "Potential impact on health services",
}

MAPEO_ICONOS = {
    "icono_agua": "agua",
    "icono_inundaciones": "inundaciones",
    "icono_incendios": "incendios",
    "icono_alimentos": "alimentos",
    "icono_arbovirosis": "arbovirosis",
    "icono_respiratorio": "respiratorio",
    "icono_servicios": "servicios",
    "icono_servicios_potencial": "servicios_potencial",
}

# ============================================================
# POSICIONES DEL MAPA / CALLOUTS
# ============================================================
LABELS = {
    "USA": (-113.0, 43.0, "Estados Unidos"),
    # México se coloca en el área gris de EE. UU. para separarlo de Guatemala.
    "MEX": (-107.0, 36.0, "México"),
    "GTM": (-121.0, 29.0, "Guatemala"),
    "HND": (-121.0, 21.3, "Honduras"),
    "SLV": (-121.0, 13.7, "El Salvador"),
    "CRI": (-121.0, 6.1, "Costa Rica"),
    "PAN": (-74.5, 16.0, "Panamá"),
    "COL": (-100.0, -1.3, "Colombia"),
    "ECU": (-100.0, -8.7, "Ecuador"),
    "PER": (-100.0, -17.0, "Perú"),
    "BOL": (-87.0, -28.7, "Bolivia"),
    "VEN": (-58.5, 0.8, "Venezuela"),
    "BRA": (-44.0, -7.3, "Brasil"),
    "CHL": (-113.0, -37.0, "Chile"),
    # Argentina se ubica abajo y a la izquierda de Uruguay para mantener
    # libre el rótulo del Océano Atlántico y evitar recortes.
    "ARG": (-56.5, -49.0, "Argentina"),
    "PRY": (-47.0, -24.5, "Paraguay"),
    "URY": (-47.0, -43.0, "Uruguay"),
    "JAM": (-81.5, 29.2, "Jamaica"),
    "PRI": (-68.8, 29.2, "Puerto Rico"),
    "VCT": (-54.0, 18.0, "San Vicente y las Granadinas"),
    "TTO": (-54.0, 7.0, "Trinidad y Tobago"),
}

# Solo nombres de países con traducción distinta al inglés.
NOMBRES_PAISES_EN = {
    "USA": "United States",
    "MEX": "Mexico",
    "PAN": "Panama",
    "PER": "Peru",
    "BRA": "Brazil",
    "VCT": "St. Vincent and the Grenadines",
    "TTO": "Trinidad and Tobago",
}

TARGET = {
    # Punto de referencia nacional (no localización del evento en California).
    "USA": (-99.0, 39.5),
    "VEN": (-66.5, 7.0),
    "MEX": (-102.0, 23.5), "GTM": (-90.4, 15.7), "HND": (-86.7, 14.8),
    "SLV": (-88.9, 13.7), "CRI": (-84.2, 9.8), "PAN": (-80.3, 8.5),
    "COL": (-74.5, 4.2), "ECU": (-78.4, -1.5), "PER": (-75.5, -9.5),
    "BOL": (-64.8, -16.8), "BRA": (-52.0, -10.0), "CHL": (-71.2, -33.5),
    "ARG": (-63.5, -34.5), "PRY": (-58.4, -23.4), "URY": (-56.0, -32.8),
    "JAM": (-77.3, 18.2), "PRI": (-66.4, 18.2), "VCT": (-61.2, 13.2), "TTO": (-61.2, 10.5),
}

ROUTES = {
    "USA": [(-107.4, 40.0), TARGET["USA"]],
    "VEN": [(-59.0, 0.2), (-63.0, 0.2), TARGET["VEN"]],
    # Línea recta vertical desde México hacia el bloque ubicado en EE. UU.
    "MEX": [(-102.0, 30.0), TARGET["MEX"]],
    # Guatemala se mantiene por debajo de la ruta de México.
    "GTM": [(-108.0, 23.8), (-101.0, 22.2), (-95.0, 18.7), TARGET["GTM"]],
    "HND": [(-108.0, 18.2), (-99.0, 17.5), (-93.0, 16.0), TARGET["HND"]],
    "SLV": [(-108.0, 10.6), (-99.0, 10.8), (-94.0, 12.4), TARGET["SLV"]],
    "CRI": [(-108.0, 3.0), (-99.0, 3.8), (-93.0, 5.5), (-88.0, 7.8), TARGET["CRI"]],
    "PAN": [(-76.0, 13.1), (-77.2, 12.3), (-78.5, 10.8), (-79.4, 9.5), TARGET["PAN"]],
    "COL": [(-86.0, -1.5), (-81.0, -1.5), (-77.5, 1.0), TARGET["COL"]],
    "ECU": [(-88.0, -9.0), (-82.0, -9.0), (-77.0, -6.2), (-77.0, -3.5), TARGET["ECU"]],
    "PER": [(-87.0, -17.3), (-81.5, -17.3), (-78.5, -12.0), TARGET["PER"]],
    "BOL": [(-78.0, -28.8), (-71.5, -28.8), (-67.5, -21.5), TARGET["BOL"]],
    "BRA": [(-45.0, -8.1), (-48.5, -8.1), TARGET["BRA"]],
    "CHL": [(-100.0, -39.5), (-84.0, -39.5), (-75.0, -35.5), TARGET["CHL"]],
    "ARG": [(-56.0, -47.8), (-58.0, -43.5), (-60.8, -38.0), TARGET["ARG"]],
    "PRY": [(-48.0, -25.0), (-53.0, -25.0), TARGET["PRY"]],
    "URY": [(-48.0, -43.3), (-50.5, -43.3), (-52.5, -38.0), (-54.3, -34.6), TARGET["URY"]],
    "JAM": [(-76.8, 28.0), (-76.8, 23.0), TARGET["JAM"]],
    "PRI": [(-64.8, 28.0), (-65.4, 23.0), TARGET["PRI"]],
    "VCT": [(-55.0, 16.8), (-58.0, 16.8), (-59.5, 14.5), TARGET["VCT"]],
    "TTO": [(-55.0, 6.0), (-58.0, 6.0), (-60.0, 8.2), TARGET["TTO"]],
}

TAMANOS_ICONOS = {
    "MEX": 24,
    "GTM": 25,
    "COL": 23,
    "PER": 23,
    "ECU": 24,
    # Brasil concentra varios pictogramas en el SitRep actual; se reduce
    # ligeramente el tamaño para mantenerlos dentro del área cartográfica.
    "BRA": 22,
    "VEN": 21,
}
DESPLAZAMIENTO_ICONOS_X = {
    "COL": -6.0,
    # Mueve el bloque de Brasil hacia el interior del país para evitar
    # que los pictogramas invadan el panel de leyenda.
    "BRA": -8.5,
}
DESPLAZAMIENTO_ICONOS_Y = -3.0
DESPLAZAMIENTO_ICONOS_Y_EXTRA = {
    # Al usar dos filas, se baja el bloque completo para separarlo del rótulo.
    "BRA": -3.0,
}
MAX_ICONOS_POR_FILA = {
    # Brasil puede tener hasta siete amenazas/impactos simultáneos.
    "BRA": 4,
}

# Distribución del mapa exportable desde SitRep 4. El encuadre ampliado
# permite aprovechar el Pacífico sin colocar pictogramas sobre otros países.
# LABELS y ROUTES originales se conservan para el dashboard interactivo y
# para reproducir las ediciones anteriores.
LABELS_PACIFICO_SITREP4 = {
    "GTM": (-126.0, 29.8, "Guatemala"),
    "HND": (-126.0, 22.3, "Honduras"),
    "SLV": (-126.0, 14.8, "El Salvador"),
    "CRI": (-126.0, 7.3, "Costa Rica"),
    "PAN": (-126.0, -0.2, "Panamá"),
    "COL": (-112.0, -7.7, "Colombia"),
    "ECU": (-112.0, -15.0, "Ecuador"),
    "PER": (-112.0, -22.3, "Perú"),
    "BOL": (-107.0, -30.5, "Bolivia"),
    "CHL": (-119.0, -46.0, "Chile"),
}
ROUTES_PACIFICO_SITREP4 = {
    "GTM": [(-100.0, 26.6), (-97.0, 22.0), (-95.0, 19.0), TARGET["GTM"]],
    "HND": [(-99.2, 19.3), (-96.0, 18.4), (-93.0, 16.0), TARGET["HND"]],
    "SLV": [(-104.5, 11.8), (-99.0, 11.8), (-94.0, 12.4), TARGET["SLV"]],
    "CRI": [(-104.5, 4.3), (-99.0, 4.3), (-93.0, 5.5), (-88.0, 7.8), TARGET["CRI"]],
    "PAN": [(-110.0, -3.2), (-98.0, -3.2), (-90.0, 0.0), (-82.0, 6.5), TARGET["PAN"]],
    "COL": [(-82.5, -10.7), (-80.0, -10.7), (-76.3, -3.4), TARGET["COL"]],
    "ECU": [(-90.0, -18.0), (-83.0, -18.0), (-80.5, -7.0), TARGET["ECU"]],
    "PER": [(-87.0, -25.3), (-83.0, -25.3), (-78.5, -12.0), TARGET["PER"]],
    "BOL": [(-92.0, -30.5), (-74.5, -30.5), (-67.5, -21.5), TARGET["BOL"]],
    "CHL": [(-102.0, -49.0), (-87.0, -49.0), (-76.0, -38.0), TARGET["CHL"]],
}

# ============================================================
# CARGA DE LA BASE
# ============================================================
def cargar_sitrep():
    if not RUTA_BASE.exists():
        raise FileNotFoundError(f"No se encontró la base maestra: {RUTA_BASE}")

    base = pd.read_csv(RUTA_BASE, encoding="utf-8")
    requeridas = ["sitrep_id", "sitrep_numero", "fecha_corte", "iso3", "pais", "prioridad", *MAPEO_ICONOS]
    faltan = [c for c in requeridas if c not in base.columns]
    if faltan:
        raise ValueError("Faltan columnas en la base maestra: " + ", ".join(faltan))

    base["fecha_corte"] = pd.to_datetime(base["fecha_corte"], errors="coerce")
    base["fecha_publicacion"] = pd.to_datetime(base["fecha_publicacion"], errors="coerce")
    base["sitrep_numero"] = pd.to_numeric(base["sitrep_numero"], errors="coerce")

    if SITREP_ID is None:
        n = base["sitrep_numero"].max()
        cand = base[base["sitrep_numero"] == n]
        f = cand["fecha_corte"].max()
        sitrep_id = cand.loc[cand["fecha_corte"] == f, "sitrep_id"].astype(str).iloc[0]
    else:
        sitrep_id = SITREP_ID

    s = base[base["sitrep_id"].astype(str) == str(sitrep_id)].copy()
    if s.empty:
        raise ValueError(f"No hay registros para {sitrep_id}")
    if s["iso3"].duplicated().any():
        dup = sorted(s.loc[s["iso3"].duplicated(False), "iso3"].astype(str).unique())
        raise ValueError("ISO3 duplicados dentro del SitRep: " + ", ".join(dup))

    for c in MAPEO_ICONOS:
        s[c] = pd.to_numeric(s[c], errors="coerce").fillna(0).astype(int)
        if not set(s[c].unique()).issubset({0, 1}):
            raise ValueError(f"{c} solo puede contener 0/1")

    # Regla cartográfica SitRep 2 y 3: cualquier marca en Tabla 1 activa
    # su pictograma de servicios, sin importar el tipo de símbolo.
    # Si ambas están activas, amenazas() muestra solo afectación observada.
    if {"tabla1_orden", "tabla1_servicios_observado", "tabla1_servicios_potencial"}.issubset(s.columns):
        filas_tabla1 = pd.to_numeric(s["tabla1_orden"], errors="coerce").notna()
        for origen, destino in (
            ("tabla1_servicios_observado", "icono_servicios"),
            ("tabla1_servicios_potencial", "icono_servicios_potencial"),
        ):
            s.loc[filas_tabla1, destino] = (
                s.loc[filas_tabla1, origen].fillna("").astype(str).str.strip().ne("").astype(int)
            )

    validas = {"Alta", "Media", "Baja", "Sin priorización"}
    if not set(s["prioridad"].dropna()).issubset(validas):
        raise ValueError("Hay prioridades no reconocidas en la base maestra")

    def amenazas(fila):
        """Aplica jerarquía cartográfica en servicios: observado > potencial."""
        salida = []
        servicio_observado = int(fila.get("icono_servicios", 0)) == 1

        for col, clave in MAPEO_ICONOS.items():
            if fila[col] != 1:
                continue
            if clave == "servicios_potencial" and servicio_observado:
                continue
            salida.append(clave)

        return salida

    df = pd.DataFrame({
        "pais": s["pais"].astype(str),
        "iso": s["iso3"].astype(str).str.upper().str.strip(),
        "prioridad": s["prioridad"].astype(str).str.strip(),
    })
    df["amenazas"] = s.apply(amenazas, axis=1).tolist()

    return s, df, str(sitrep_id)

# ============================================================
# ICONOS VECTORIALES
# ============================================================
def segmento(x1, y1, x2, y2, ancho, color="white"):
    dx, dy = x2 - x1, y2 - y1
    longitud = math.hypot(dx, dy) or 1
    px, py = -dy / longitud * ancho / 2, dx / longitud * ancho / 2
    return Polygon([(x1+px,y1+py),(x2+px,y2+py),(x2-px,y2-py),(x1-px,y1-py)], closed=True, facecolor=color, edgecolor="none")

def base_icono(size, color):
    da = DrawingArea(size, size, 0, 0)
    r = size / 2
    da.add_artist(Circle((r, r), r-1, facecolor=color, edgecolor="white", linewidth=.8))
    return da

def icono_agua(size=27):
    da = base_icono(size, COLORES_AMENAZA["agua"])
    v=[(.50,.82),(.61,.67),(.70,.51),(.69,.37),(.68,.22),(.60,.13),(.50,.13),(.40,.13),(.32,.22),(.31,.37),(.30,.51),(.39,.67),(.50,.82),(.50,.82)]
    codes=[MplPath.MOVETO]+[MplPath.CURVE4]*12+[MplPath.CLOSEPOLY]
    da.add_artist(PathPatch(MplPath([(size*x,size*y) for x,y in v],codes),facecolor="white",edgecolor="none"))
    return da

def icono_incendios(size=27):
    da=base_icono(size,COLORES_AMENAZA["incendios"])
    pts=[(.50,.82),(.39,.63),(.42,.51),(.32,.38),(.37,.23),(.50,.14),(.63,.22),(.69,.38),(.60,.53),(.58,.67)]
    da.add_artist(Polygon([(size*x,size*y) for x,y in pts],closed=True,facecolor="white",edgecolor="none"))
    da.add_artist(Ellipse((size*.50,size*.34),size*.13,size*.22,facecolor=COLORES_AMENAZA["incendios"],edgecolor="none"))
    return da

def icono_inundaciones(size=27):
    da=base_icono(size,COLORES_AMENAZA["inundaciones"])
    for x,y,r in [(.38,.60,.09),(.51,.64,.13),(.64,.59,.09)]: da.add_artist(Circle((size*x,size*y),size*r,facecolor="white",edgecolor="none"))
    da.add_artist(Rectangle((size*.33,size*.51),size*.38,size*.10,facecolor="white",edgecolor="none"))
    for x in [.40,.52,.64]: da.add_artist(segmento(size*x,size*.43,size*(x-.035),size*.28,size*.04))
    return da

def icono_arbovirosis(size=27):
    da=base_icono(size,COLORES_AMENAZA["arbovirosis"])
    da.add_artist(Ellipse((size*.50,size*.47),size*.07,size*.23,facecolor="white",edgecolor="none"))
    da.add_artist(Circle((size*.50,size*.63),size*.035,facecolor="white",edgecolor="none"))
    for x,ang in [(.40,28),(.60,-28)]: da.add_artist(Ellipse((size*x,size*.54),size*.18,size*.075,angle=ang,fill=False,edgecolor="white",linewidth=.8))
    for x1,y1,x2,y2 in [(.47,.54,.29,.68),(.47,.48,.27,.48),(.47,.41,.30,.29),(.53,.54,.71,.68),(.53,.48,.73,.48),(.53,.41,.70,.29)]: da.add_artist(segmento(size*x1,size*y1,size*x2,size*y2,size*.025))
    da.add_artist(segmento(size*.50,size*.66,size*.50,size*.77,size*.025))
    return da

def icono_alimentos(size=27):
    da=base_icono(size,COLORES_AMENAZA["alimentos"])
    da.add_artist(segmento(size*.50,size*.19,size*.50,size*.75,size*.04))
    for yy,lado in [(.34,-1),(.42,1),(.50,-1),(.58,1),(.66,-1)]:
        xf=.50+lado*.12
        da.add_artist(segmento(size*.50,size*yy,size*xf,size*(yy+.055),size*.025))
        da.add_artist(Ellipse((size*xf,size*(yy+.055)),size*.08,size*.04,angle=35*lado,facecolor="white",edgecolor="none"))
    return da

def icono_respiratorio(size=27):
    da=base_icono(size,COLORES_AMENAZA["respiratorio"])
    da.add_artist(segmento(size*.50,size*.73,size*.50,size*.51,size*.055))
    da.add_artist(segmento(size*.50,size*.54,size*.42,size*.46,size*.045)); da.add_artist(segmento(size*.50,size*.54,size*.58,size*.46,size*.045))
    da.add_artist(Ellipse((size*.39,size*.37),size*.20,size*.34,angle=-8,facecolor="white",edgecolor="none")); da.add_artist(Ellipse((size*.61,size*.37),size*.20,size*.34,angle=8,facecolor="white",edgecolor="none"))
    return da

def icono_servicios(size=27):
    da=base_icono(size,COLORES_AMENAZA["servicios"])
    da.add_artist(Rectangle((size*.44,size*.25),size*.12,size*.50,facecolor="white",edgecolor="none")); da.add_artist(Rectangle((size*.25,size*.44),size*.50,size*.12,facecolor="white",edgecolor="none"))
    return da

def icono_servicios_potencial(size=27):
    da=base_icono(size,COLORES_AMENAZA["servicios_potencial"])
    da.add_artist(Rectangle((size*.44,size*.25),size*.12,size*.50,facecolor="white",edgecolor="none")); da.add_artist(Rectangle((size*.25,size*.44),size*.50,size*.12,facecolor="white",edgecolor="none"))
    return da

ICONOS={"agua":icono_agua,"inundaciones":icono_inundaciones,"incendios":icono_incendios,"alimentos":icono_alimentos,"arbovirosis":icono_arbovirosis,"respiratorio":icono_respiratorio,"servicios":icono_servicios,"servicios_potencial":icono_servicios_potencial}

def poner_iconos(ax, x, y, amenazas, size=27, max_por_fila=None):
    """Dibuja pictogramas en una o varias filas sin desbordar el mapa."""
    if not amenazas:
        return

    if not max_por_fila or len(amenazas) <= max_por_fila:
        grupo = HPacker(
            children=[ICONOS[a](size) for a in amenazas],
            align="center",
            pad=0,
            sep=5,
        )
    else:
        filas = []
        for inicio in range(0, len(amenazas), max_por_fila):
            lote = amenazas[inicio:inicio + max_por_fila]
            filas.append(
                HPacker(
                    children=[ICONOS[a](size) for a in lote],
                    align="center",
                    pad=0,
                    sep=5,
                )
            )
        grupo = VPacker(
            children=filas,
            align="left",
            pad=0,
            sep=5,
        )

    ax.add_artist(
        AnnotationBbox(
            grupo,
            (x, y),
            xycoords="data",
            frameon=False,
            box_alignment=(0, .5),
            zorder=25,
        )
    )

# ============================================================
# LOGO
# ============================================================
def recortar_logo(ruta):
    img=Image.open(ruta).convert("RGBA")
    bbox=img.getchannel("A").getbbox()
    if bbox: img=img.crop(bbox)
    fondo=Image.new("RGBA",img.size,(255,255,255,255))
    bbox=ImageChops.difference(img,fondo).convert("L").getbbox()
    return img.crop(bbox) if bbox else img

# ============================================================
# MAPA
# ============================================================
def main(idioma="es"):
    if idioma not in ("es", "en"):
        raise ValueError("El idioma debe ser 'es' o 'en'.")

    seleccion, df, sitrep_id = cargar_sitrep()
    if not RUTA_GPKG.exists(): raise FileNotFoundError(f"No se encontró el GeoPackage: {RUTA_GPKG}")
    try: mundo=gpd.read_file(RUTA_GPKG,engine="pyogrio")
    except Exception: mundo=gpd.read_file(RUTA_GPKG)
    for c in ["ISO_CC","CONTINENT"]:
        if c not in mundo.columns: raise ValueError(f"El GeoPackage no contiene {c}")
    if mundo.crs is None: raise ValueError("El GeoPackage no tiene CRS definido")
    mundo=mundo.to_crs("EPSG:4326")
    americas=mundo[(mundo["CONTINENT"].isin(["North America","South America"])) | (mundo["ISO_CC"].isin(df["iso"]))].copy()

    prioridad_por_iso=df.set_index("iso")["prioridad"].to_dict(); amenazas_por_iso=df.set_index("iso")["amenazas"].to_dict()
    americas["prioridad"]=americas["ISO_CC"].map(prioridad_por_iso)
    faltan=set(df["iso"])-set(americas["ISO_CC"].dropna().astype(str))
    if faltan: print("⚠️ ISO no encontrados en el GeoPackage:",sorted(faltan))

    fecha_corte=seleccion["fecha_corte"].max().strftime("%Y-%m-%d")
    fecha_publicacion=seleccion["fecha_publicacion"].max().strftime("%Y-%m-%d")
    n=int(seleccion["sitrep_numero"].max())
    # Conservar el nombre original del español y añadir _EN para inglés.
    sufijo_idioma = "_EN" if idioma == "en" else ""
    nombre_archivo = f"Mapa_prioridades_amenazas_salud_El_Nino_OPS_SitRep{n:02d}_{fecha_publicacion}{sufijo_idioma}"
    salida_pdf = SALIDA_DIR / f"{nombre_archivo}.pdf"
    salida_png = SALIDA_DIR / f"{nombre_archivo}.png"

    fig=plt.figure(figsize=(13,8.5),facecolor="white")
    fig.add_artist(Rectangle((.020,0),.620,1.0,transform=fig.transFigure,facecolor=AZUL_MAR,edgecolor="none",zorder=-10,clip_on=False))
    ax=fig.add_axes([.020,0,.620,1.0]); ax_leg=fig.add_axes([.655,.205,.310,.735]); ax_logo=fig.add_axes([.650,.005,.340,.195])
    # Desde el SitRep 4 se amplía el encuadre al oeste y al norte para
    # incluir la costa pacífica y todo el territorio continental contiguo
    # de Estados Unidos, con margen de océano. Se preservan los cortes anteriores.
    oeste, este, sur, norte = (-130.0, -31.0, -58.0, 51.0) if n >= 4 else (-121.5, -31.0, -58.0, 37.5)
    ax.set_facecolor(AZUL_MAR)
    ax.set_xlim(oeste, este); ax.set_ylim(sur, norte)
    ax.set_aspect("equal", adjustable="box")
    ax.add_patch(Rectangle((oeste, sur), este-oeste, norte-sur, facecolor=AZUL_MAR, edgecolor="none", zorder=0))
    americas.plot(ax=ax,color=GRIS_BASE,edgecolor=BLANCO,linewidth=.46,zorder=1)
    for prioridad,color in COLORES_PRIORIDAD.items():
        sub=americas[americas["prioridad"]==prioridad]
        if not sub.empty: sub.plot(ax=ax,color=color,edgecolor=BLANCO,linewidth=.88,zorder=3)

    labels_export = {**LABELS, **LABELS_PACIFICO_SITREP4} if n >= 4 else LABELS
    routes_export = {**ROUTES, **ROUTES_PACIFICO_SITREP4} if n >= 4 else ROUTES
    for iso,(x,y,nombre) in labels_export.items():
        if iso in {"USA", "VEN"} and (n < 4 or not amenazas_por_iso.get(iso)):
            continue
        nombre_mapa = NOMBRES_PAISES_EN.get(iso, nombre) if idioma == "en" else nombre
        ax.text(x,y,nombre_mapa,fontsize=8.6,fontweight="bold",color=TEXTO,ha="left",va="center",zorder=30)
        amenazas = amenazas_por_iso.get(iso, [])
        bolivia_dos_filas = n >= 4 and iso == "BOL" and len(amenazas) > 3
        dx = 0 if n >= 4 and iso == "COL" else DESPLAZAMIENTO_ICONOS_X.get(iso, 0)
        dy = -4.0 if bolivia_dos_filas else DESPLAZAMIENTO_ICONOS_Y_EXTRA.get(iso, 0)
        poner_iconos(
            ax,
            x + .15 + dx,
            y + DESPLAZAMIENTO_ICONOS_Y + dy,
            amenazas,
            size=22 if bolivia_dos_filas else TAMANOS_ICONOS.get(iso, 26),
            max_por_fila=3 if bolivia_dos_filas else MAX_ICONOS_POR_FILA.get(iso),
        )
        ruta=routes_export[iso]
        ax.plot([p[0] for p in ruta],[p[1] for p in ruta],color=AZUL_LINEA,linewidth=.70,solid_capstyle="round",solid_joinstyle="round",zorder=10)
        tx,ty=TARGET[iso]; ax.scatter([tx],[ty],s=10,color=AZUL_LINEA,zorder=11)

    oceano_pacifico = "P a c i f i c\nO c e a n" if idioma == "en" else "O c é a n o\nP a c í f i c o"
    oceano_atlantico = "A t l a n t i c\nO c e a n" if idioma == "en" else "O c é a n o\nA t l á n t i c o"
    ax.text(-121.0 if n >= 4 else -110,-35.5 if n >= 4 else -32.8,oceano_pacifico,fontsize=8,fontstyle="italic",color=AZUL_OCEANO,ha="center")
    ax.text(-39,-34.0,oceano_atlantico,fontsize=8,fontstyle="italic",color=AZUL_OCEANO,ha="center")
    ax.set_axis_off()

    ax_leg.set_xlim(0,1); ax_leg.set_ylim(0,1); ax_leg.axis("off")
    ax_leg.add_patch(FancyBboxPatch((.045,.025),.910,.950,boxstyle="round,pad=.012,rounding_size=.035",transform=ax_leg.transAxes,facecolor="#F8FCFE",edgecolor=BORDE_PANEL,linewidth=1))
    # En dos renglones para mantener la etiqueta íntegra dentro del panel
    # y distinguir esta priorización de una clasificación de riesgo general.
    ax_leg.text(.105,.948,"Priority based on\nmonitoring" if idioma == "en" else "Prioridad basada en\nel monitoreo",fontsize=12.5,fontweight="bold",color=AZUL_OPS,transform=ax_leg.transAxes,va="top",linespacing=1.04)
    prioridades=[
        ("#D71920", "High" if idioma == "en" else "Alta"),
        ("#FF8618", "Medium" if idioma == "en" else "Media"),
        ("#F6C344", "Low" if idioma == "en" else "Baja"),
        (GRIS_LEYENDA, "Not prioritized" if idioma == "en" else "Sin priorización"),
    ]
    for i,(color,texto) in enumerate(prioridades):
        yy=.840-i*.060
        ax_leg.scatter([.160],[yy],s=290,color=color,edgecolor="white",linewidth=.6,transform=ax_leg.transAxes,zorder=5)
        ax_leg.text(.255,yy,texto,fontsize=10,color=TEXTO,va="center",transform=ax_leg.transAxes)
    # Se abre un poco más el bloque de amenazas para evitar que los
    # pictogramas y sus etiquetas queden visualmente amontonados en PNG/PDF.
    ax_leg.plot([.1,.9],[.602,.602],color=BORDE_PANEL,linewidth=.8,transform=ax_leg.transAxes)
    ax_leg.text(.105,.562,"Hazard / health impact" if idioma == "en" else "Amenaza / impacto sanitario",fontsize=11.6,fontweight="bold",color=AZUL_OPS,transform=ax_leg.transAxes)
    orden=["agua","inundaciones","incendios","alimentos","arbovirosis","respiratorio","servicios","servicios_potencial"]
    for i,a in enumerate(orden):
        yy=.510-i*.062
        ax_leg.add_artist(
            AnnotationBbox(
                ICONOS[a](24),
                (.160,yy),
                xycoords=ax_leg.transAxes,
                frameon=False,
                box_alignment=(.5,.5),
            )
        )
        fs = 9.0 if a == "servicios_potencial" else 9.8
        ax_leg.text(
            .255,
            yy,
            ETIQUETAS_AMENAZA_EN[a] if idioma == "en" else ETIQUETAS_AMENAZA[a],
            fontsize=fs,
            color=TEXTO,
            va="center",
            transform=ax_leg.transAxes,
        )

    ax_logo.axis("off")
    ruta_logo = RUTA_LOGO_EN if idioma == "en" else RUTA_LOGO
    if not ruta_logo.is_file():
        raise FileNotFoundError(f"Falta el logo para el mapa en {idioma}: {ruta_logo}")
    logo = np.asarray(recortar_logo(ruta_logo))
    if idioma == "en":
        # El tamaño se calcula respecto al logo español para que ambos mapas
        # mantengan la misma escala visual, independientemente de la resolución
        # del PNG de PAHO (que es mucho mayor).
        logo_es = np.asarray(recortar_logo(RUTA_LOGO))
        zoom_logo = .47 * (logo_es.shape[1] / logo.shape[1]) * .85

        # Límite adicional deliberadamente compacto: máximo 48 % del ancho
        # y 65 % del alto del panel inferior derecho.
        factor_dpi = fig.dpi / 72
        panel = ax_logo.get_window_extent()
        zoom_logo = min(
            zoom_logo,
            panel.width * .48 / (logo.shape[1] * factor_dpi),
            panel.height * .65 / (logo.shape[0] * factor_dpi),
        )
    else:
        zoom_logo = .47  # Mantener exactamente el tamaño original en español.

    artista_logo = AnnotationBbox(
        OffsetImage(logo, zoom=zoom_logo, dpi_cor=True),
        (.5, .48),
        xycoords=ax_logo.transAxes,
        frameon=False,
        box_alignment=(.5, .5),
    )
    ax_logo.add_artist(artista_logo)

    # Exportar los dos productos canónicos del SitRep.
    fig.canvas.draw()
    if idioma == "en":
        # No basta con evitar desbordes: comprobar que el logo sea realmente
        # pequeño respecto al espacio disponible, tanto en PDF como en PNG.
        bbox_logo = artista_logo.get_window_extent(fig.canvas.get_renderer())
        bbox_panel = ax_logo.get_window_extent(fig.canvas.get_renderer())
        if (bbox_logo.x0 < bbox_panel.x0 - 1 or bbox_logo.x1 > bbox_panel.x1 + 1
                or bbox_logo.y0 < bbox_panel.y0 - 1 or bbox_logo.y1 > bbox_panel.y1 + 1
                or bbox_logo.width > bbox_panel.width * .49
                or bbox_logo.height > bbox_panel.height * .66):
            raise ValueError("El logo inglés no tiene el tamaño compacto esperado.")
        print(f"Logo PAHO inglés: {bbox_logo.width:.1f} x {bbox_logo.height:.1f} px "
              f"(panel: {bbox_panel.width:.1f} x {bbox_panel.height:.1f} px)")

    salida_png.unlink(missing_ok=True)
    fig.savefig(
        salida_png,
        format="png",
        dpi=350,
        facecolor="white",
        bbox_inches="tight",
        pad_inches=0,
    )
    with Image.open(salida_png) as im_png:
        im_png.verify()

    salida_pdf.unlink(missing_ok=True)
    fig.savefig(
        salida_pdf,
        format="pdf",
        facecolor="white",
        bbox_inches="tight",
        pad_inches=0,
        metadata={"CreationDate": None, "ModDate": None},
    )
    plt.close(fig)

    print(f"Idioma: {idioma}")
    print(f"SitRep: {sitrep_id}")
    print(f"Fecha de publicación: {fecha_publicacion}")
    print(f"Fecha de corte: {fecha_corte}")
    print(f"Países: {len(df)}")
    print(f"PNG: {salida_png.resolve()}")
    print(f"PDF: {salida_pdf.resolve()}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generar mapa estático SitRep (PDF y PNG).")
    parser.add_argument("--lang", choices=("es", "en"), default="es", help="Idioma del mapa.")
    main(parser.parse_args().lang)
