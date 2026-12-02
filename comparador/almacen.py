"""Almacén SQLite: histórico de precios y caché de búsquedas, fichas e ingredientes."""

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from comparador.modelo import Articulo, Cantidad, Ficha

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS articulos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tienda TEXT NOT NULL,
    id_tienda TEXT NOT NULL,
    nombre TEXT NOT NULL,
    marca TEXT,
    formato TEXT NOT NULL,
    contenido_valor REAL,
    contenido_unidad TEXT,
    al_peso INTEGER NOT NULL,
    url TEXT NOT NULL,
    categoria TEXT,
    ean TEXT,
    UNIQUE (tienda, id_tienda)
);
CREATE TABLE IF NOT EXISTS precios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    articulo_id INTEGER NOT NULL REFERENCES articulos(id),
    fecha TEXT NOT NULL,
    precio_lineal REAL NOT NULL,
    descuento_directo REAL,
    valor_vale REAL,
    precio_efectivo REAL,
    precio_unidad_base REAL,
    en_oferta INTEGER NOT NULL,
    texto_oferta TEXT,
    precio_socio REAL,
    disponible INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_precios_articulo ON precios(articulo_id, fecha);
CREATE TABLE IF NOT EXISTS busquedas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tienda TEXT NOT NULL,
    termino TEXT NOT NULL,
    fecha TEXT NOT NULL,
    agotada INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_busquedas ON busquedas(tienda, termino, fecha);
CREATE TABLE IF NOT EXISTS busqueda_articulos (
    busqueda_id INTEGER NOT NULL REFERENCES busquedas(id),
    posicion INTEGER NOT NULL,
    precio_id INTEGER NOT NULL REFERENCES precios(id),
    PRIMARY KEY (busqueda_id, posicion)
);
CREATE TABLE IF NOT EXISTS fichas (
    tienda TEXT NOT NULL,
    id_tienda TEXT NOT NULL,
    nombre TEXT NOT NULL,
    formato TEXT NOT NULL,
    ingredientes TEXT,
    ean TEXT,
    fuente TEXT NOT NULL,
    fecha TEXT NOT NULL,
    PRIMARY KEY (tienda, id_tienda)
);
CREATE TABLE IF NOT EXISTS off (
    clave TEXT PRIMARY KEY,
    ingredientes TEXT,
    fecha TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS totales_cesta (
    fecha TEXT NOT NULL,
    clave_cesta TEXT NOT NULL,
    modo TEXT NOT NULL,
    total REAL NOT NULL,
    productos_incluidos INTEGER NOT NULL,
    ids_productos TEXT NOT NULL DEFAULT '',
    fiable INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (fecha, clave_cesta, modo)
);
"""


TTL_VACIO_HORAS = 1  # un resultado vacío sin cadena de reintentos agotada se repite pronto


def _ahora(ahora: datetime | None) -> datetime:
    return ahora if ahora is not None else datetime.now()


class Almacen:
    def __init__(self, ruta: Path):
        ruta = Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(ruta)
        self._con.executescript(_ESQUEMA)
        columnas = {f[1] for f in self._con.execute("PRAGMA table_info(busquedas)")}
        if "agotada" not in columnas:  # bases creadas antes de esta columna
            self._con.execute("ALTER TABLE busquedas ADD COLUMN agotada INTEGER NOT NULL DEFAULT 0")
        columnas = {f[1] for f in self._con.execute("PRAGMA table_info(totales_cesta)")}
        for nombre, definicion in (("ids_productos", "TEXT NOT NULL DEFAULT ''"),
                                   ("fiable", "INTEGER NOT NULL DEFAULT 1")):
            if nombre not in columnas:  # bases creadas antes de estas columnas
                self._con.execute(f"ALTER TABLE totales_cesta ADD COLUMN {nombre} {definicion}")
        self._con.commit()

    def cerrar(self) -> None:
        self._con.close()

    # --- búsquedas y precios ---

    def guardar_busqueda(self, tienda: str, termino: str,
                         articulos: list[Articulo], *, ahora: datetime | None = None,
                         agotada: bool = False) -> None:
        """Guarda una búsqueda. Un resultado vacío solo vale `max_horas` si `agotada` (se
        probaron todas las versiones simplificadas del término); si no, `TTL_VACIO_HORAS`."""
        con = self._con
        with con:
            busqueda_id = con.execute(
                "INSERT INTO busquedas (tienda, termino, fecha, agotada) VALUES (?, ?, ?, ?)",
                (tienda, termino, _ahora(ahora).isoformat(), int(agotada)),
            ).lastrowid
            for pos, a in enumerate(articulos):
                con.execute(
                    """INSERT INTO articulos (tienda, id_tienda, nombre, marca, formato,
                           contenido_valor, contenido_unidad, al_peso, url, categoria, ean)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(tienda, id_tienda) DO UPDATE SET
                           nombre=excluded.nombre, marca=excluded.marca,
                           formato=excluded.formato,
                           contenido_valor=excluded.contenido_valor,
                           contenido_unidad=excluded.contenido_unidad,
                           al_peso=excluded.al_peso, url=excluded.url,
                           categoria=excluded.categoria, ean=excluded.ean""",
                    (a.tienda, a.id_tienda, a.nombre, a.marca, a.formato,
                     a.contenido.valor if a.contenido else None,
                     a.contenido.unidad if a.contenido else None,
                     int(a.al_peso), a.url, a.categoria, a.ean),
                )
                articulo_id = con.execute(
                    "SELECT id FROM articulos WHERE tienda=? AND id_tienda=?",
                    (a.tienda, a.id_tienda),
                ).fetchone()[0]
                precio_id = con.execute(
                    """INSERT INTO precios (articulo_id, fecha, precio_lineal,
                           precio_efectivo, precio_unidad_base, en_oferta, texto_oferta,
                           precio_socio, disponible)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (articulo_id, a.fecha, a.precio, a.precio, a.precio_unidad_base,
                     int(a.en_oferta), a.texto_oferta, a.precio_socio, int(a.disponible)),
                ).lastrowid
                con.execute(
                    "INSERT INTO busqueda_articulos (busqueda_id, posicion, precio_id) VALUES (?,?,?)",
                    (busqueda_id, pos, precio_id),
                )

    def _ultima(self, tienda: str, termino: str) -> tuple[list[Articulo], str, bool] | None:
        fila = self._con.execute(
            "SELECT id, fecha, agotada FROM busquedas WHERE tienda=? AND termino=? "
            "ORDER BY fecha DESC, id DESC LIMIT 1",
            (tienda, termino),
        ).fetchone()
        if fila is None:
            return None
        busqueda_id, fecha, agotada = fila
        filas = self._con.execute(
            """SELECT a.tienda, a.id_tienda, a.nombre, a.marca, a.formato,
                      a.contenido_valor, a.contenido_unidad, a.al_peso,
                      p.precio_lineal, p.precio_unidad_base, p.en_oferta, p.texto_oferta,
                      p.precio_socio, p.disponible, a.url, a.categoria, a.ean, p.fecha
               FROM busqueda_articulos ba
               JOIN precios p ON p.id = ba.precio_id
               JOIN articulos a ON a.id = p.articulo_id
               WHERE ba.busqueda_id=? ORDER BY ba.posicion""",
            (busqueda_id,),
        ).fetchall()
        articulos = [
            Articulo(
                tienda=f[0], id_tienda=f[1], nombre=f[2], marca=f[3], formato=f[4],
                contenido=Cantidad(f[5], f[6]) if f[5] is not None else None,
                al_peso=bool(f[7]), precio=f[8], precio_unidad_base=f[9],
                en_oferta=bool(f[10]), texto_oferta=f[11], precio_socio=f[12],
                disponible=bool(f[13]), url=f[14], categoria=f[15], ean=f[16], fecha=f[17],
            )
            for f in filas
        ]
        return articulos, fecha, bool(agotada)

    def busqueda_reciente(self, tienda: str, termino: str, max_horas: float,
                          *, ahora: datetime | None = None) -> list[Articulo] | None:
        res = self._ultima(tienda, termino)
        if res is None:
            return None
        articulos, fecha, agotada = res
        if not articulos and not agotada:
            max_horas = min(max_horas, TTL_VACIO_HORAS)
        if _ahora(ahora) - datetime.fromisoformat(fecha) > timedelta(hours=max_horas):
            return None
        return articulos

    def ultima_busqueda(self, tienda: str, termino: str) -> tuple[list[Articulo], str] | None:
        res = self._ultima(tienda, termino)
        return None if res is None else res[:2]

    def historial_precio(self, tienda: str, id_tienda: str, desde: datetime,
                         ahora: datetime | None = None) -> list[tuple[datetime, float, bool]]:
        """Registros de precio de lineal (nunca el de socio) entre `desde` y `ahora`,
        de más antiguo a más reciente: (fecha, precio_lineal, en_oferta)."""
        filas = self._con.execute(
            """SELECT p.fecha, p.precio_lineal, p.en_oferta
               FROM precios p JOIN articulos a ON a.id = p.articulo_id
               WHERE a.tienda=? AND a.id_tienda=? AND p.disponible=1 AND p.fecha>=? AND p.fecha<=?
               ORDER BY p.fecha, p.id""",
            (tienda, id_tienda, desde.isoformat(), _ahora(ahora).isoformat()),
        ).fetchall()
        return [(datetime.fromisoformat(f), precio, bool(oferta)) for f, precio, oferta in filas]

    # --- fichas ---

    def guardar_ficha(self, tienda: str, id_tienda: str, ficha: Ficha, nombre: str,
                      formato: str, *, ahora: datetime | None = None) -> None:
        with self._con:
            self._con.execute(
                "INSERT OR REPLACE INTO fichas (tienda, id_tienda, nombre, formato, "
                "ingredientes, ean, fuente, fecha) VALUES (?,?,?,?,?,?,?,?)",
                (tienda, id_tienda, nombre, formato, ficha.ingredientes, ficha.ean,
                 ficha.fuente, _ahora(ahora).isoformat()),
            )

    def ficha_reciente(self, tienda: str, id_tienda: str, max_dias: float, nombre: str,
                       formato: str, *, ahora: datetime | None = None) -> Ficha | None:
        f = self._con.execute(
            "SELECT nombre, formato, ingredientes, ean, fuente, fecha FROM fichas "
            "WHERE tienda=? AND id_tienda=?",
            (tienda, id_tienda),
        ).fetchone()
        if f is None or f[0] != nombre or f[1] != formato:
            return None
        if _ahora(ahora) - datetime.fromisoformat(f[5]) > timedelta(days=max_dias):
            return None
        return Ficha(ingredientes=f[2], ean=f[3], fuente=f[4])

    # --- Open Food Facts ---

    def guardar_off(self, clave: str, ingredientes: str | None,
                    *, ahora: datetime | None = None) -> None:
        with self._con:
            self._con.execute(
                "INSERT OR REPLACE INTO off (clave, ingredientes, fecha) VALUES (?,?,?)",
                (clave, ingredientes, _ahora(ahora).isoformat()),
            )

    def off_reciente(self, clave: str, max_dias: float,
                     *, ahora: datetime | None = None) -> tuple[bool, str | None]:
        f = self._con.execute(
            "SELECT ingredientes, fecha FROM off WHERE clave=?", (clave,)
        ).fetchone()
        if f is None or _ahora(ahora) - datetime.fromisoformat(f[1]) > timedelta(days=max_dias):
            return (False, None)
        return (True, f[0])

    # --- totales de cesta por semana ---

    def guardar_total_cesta(self, fecha: str, clave_cesta: str, modo: str, total: float,
                            ids_productos: str, fiable: bool = True) -> None:
        """Guarda el total de una cesta (fecha aaaa-mm-dd); el del mismo día se reemplaza.

        `ids_productos` son los ids de la lista incluidos, ordenados y separados por comas
        («1,3,7»). Una ejecución no fiable se guarda, pero no pisa una fiable del mismo día.
        """
        fecha = fecha[:10]
        with self._con:
            if not fiable and self._con.execute(
                    "SELECT 1 FROM totales_cesta WHERE fecha=? AND clave_cesta=? AND modo=? "
                    "AND fiable=1", (fecha, clave_cesta, modo)).fetchone():
                return
            self._con.execute(
                "INSERT OR REPLACE INTO totales_cesta (fecha, clave_cesta, modo, total, "
                "productos_incluidos, ids_productos, fiable) VALUES (?,?,?,?,?,?,?)",
                (fecha, clave_cesta, modo, total,
                 len([i for i in ids_productos.split(",") if i]), ids_productos, int(fiable)),
            )

    def totales_anteriores(self, clave_cesta: str, modo: str, antes_de: str,
                           semanas: int = 8) -> list[tuple[str, float, str, bool]]:
        """(fecha, total, ids_productos, fiable) de las `semanas` anteriores a `antes_de`
        (sin ese día), el más reciente primero."""
        fin = date.fromisoformat(antes_de[:10])
        desde = (fin - timedelta(weeks=semanas)).isoformat()
        return [(f, t, ids, bool(fi)) for f, t, ids, fi in self._con.execute(
            "SELECT fecha, total, ids_productos, fiable FROM totales_cesta "
            "WHERE clave_cesta=? AND modo=? AND fecha<? AND fecha>=? "
            "ORDER BY fecha DESC LIMIT 400",
            (clave_cesta, modo, fin.isoformat(), desde))]
