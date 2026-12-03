"""Local persistence layer.

A single SQLite file holds everything we've ever pulled from Garmin.
This is what makes daily automated syncs cheap: each run only needs to
fetch the days that are missing (see `DataStore.missing_dates`) instead
of re-downloading the whole year every time, and it's also what lets you
ask Claude questions over your *entire* history instead of just today.

SQLite was chosen deliberately over a hosted DB: it's zero-config,
ships with Python, and is more than enough for a single person's daily
metrics. Swap it for Postgres later if this ever needs multi-user support.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import zlib
from array import array
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .models import (
    Activity, ActivityLap, BodyBatteryDay, DailyStats, FloorsRecord, HRVRecord,
    HydrationRecord, IntensityMinutes, PersonalRecord, RacePrediction,
    RespirationRecord, SleepRecord, SpO2Record, TrainingReadiness,
    TrainingStatus, VO2MaxRecord,
)

DEFAULT_DB_PATH = Path.home() / ".tridata" / "data.sqlite3"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS activities (
    activity_id TEXT PRIMARY KEY,
    activity_date TEXT NOT NULL,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS daily_stats (
    stat_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sleep (
    sleep_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hrv (
    hrv_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_activities_date ON activities(activity_date);
CREATE TABLE IF NOT EXISTS vo2max (
    vo2max_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS training_readiness (
    readiness_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS training_status (
    status_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS body_battery (
    bb_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS spo2 (
    spo2_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS respiration (
    respiration_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS floors (
    floors_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS intensity_minutes (
    intensity_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hydration (
    hydration_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS personal_records (
    record_id TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS race_predictions (
    prediction_date TEXT PRIMARY KEY,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activity_laps (
    activity_id TEXT NOT NULL,
    lap_index INTEGER NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (activity_id, lap_index)
);
CREATE TABLE IF NOT EXISTS activity_lap_sync_state (
    activity_id TEXT PRIMARY KEY,
    lap_count INTEGER NOT NULL,
    synced_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS multisport_children_state (
    activity_id TEXT PRIMARY KEY,
    child_count INTEGER NOT NULL,
    synced_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activity_weather (
    activity_id TEXT PRIMARY KEY,
    temp_c REAL,
    apparent_temp_c REAL,
    humidity_pct REAL,
    wind_speed_kmh REAL,
    wind_direction_deg REAL,
    condition TEXT,
    station_name TEXT,
    synced_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sync_estado (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    ok_en TEXT,
    fallo_en TEXT,
    fallo_motivo TEXT
);
CREATE TABLE IF NOT EXISTS activity_detail (
    activity_id TEXT PRIMARY KEY,
    estado TEXT NOT NULL CHECK (estado IN ('traido', 'intentado')),
    puntos INTEGER NOT NULL,
    formato INTEGER,
    datos BLOB,
    traido_en TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activity_detail_copia (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    ruta TEXT NOT NULL,
    hecha_en TEXT NOT NULL
);
"""

# -- Unit 094 (R-246): the detail second by second, compressed ---------------------------------------------------------
# `activity_detail.datos` (formato 1) is zlib of the six series one after the other, each a little-endian array of
# `puntos` integers at a fixed resolution; a point Garmin did not give is the series' «hueco» value (the mask):
#   t          'I' tenths of a second from the start (sumDuration)     hueco 2**32-1
#   distancia  'I' decimetres                                          hueco 2**32-1
#   pulso      'B' bpm (0 is no HR, as Garmin never gives 0)           hueco 0
#   velocidad  'H' mm/s                                                hueco 2**16-1
#   altura     'i' decimetres (it can be under the sea)                hueco -2**31
#   potencia   'H' watts                                               hueco 2**16-1
# ~17 B per point before zlib: a 75-minute run (4,500 points) stays far under 100 KB. Reading gives back floats at
# that resolution and None in the gaps. `estado` 'intentado' (G-63): Garmin gave no detail or no HR; no `datos`.
FORMATO_DETALLE = 1
_SERIES_DETALLE = (("t", "I", 10, 2**32 - 1), ("distancia", "I", 10, 2**32 - 1), ("pulso", "B", 1, 0),
                   ("velocidad", "H", 1000, 2**16 - 1), ("altura", "i", 10, -(2**31)), ("potencia", "H", 1, 2**16 - 1))
_LIMITES_TIPO = {"I": (0, 2**32 - 2), "B": (1, 255), "H": (0, 2**16 - 2), "i": (-(2**31) + 1, 2**31 - 1)}


def _comprimir_detalle(series: Mapping[str, list[float | None]]) -> tuple[int, bytes]:
    n = len(series["t"])
    trozos = []
    for nombre, tipo, escala, hueco in _SERIES_DETALLE:
        bajo, alto = _LIMITES_TIPO[tipo]
        valores = list(series.get(nombre) or [None] * n)
        if len(valores) != n:
            raise ValueError(f"the series {nombre} has {len(valores)} points, not {n}")
        enteros = array(tipo, (hueco if v is None or v != v else min(alto, max(bajo, round(v * escala)))
                               for v in valores))
        if sys.byteorder == "big":
            enteros.byteswap()
        trozos.append(enteros.tobytes())
    return n, zlib.compress(b"".join(trozos), 6)


def _descomprimir_detalle(n: int, datos: bytes) -> dict[str, list[float | None]]:
    crudo, inicio, series = zlib.decompress(datos), 0, {}
    for nombre, tipo, escala, hueco in _SERIES_DETALLE:
        enteros = array(tipo)
        fin = inicio + n * enteros.itemsize
        enteros.frombytes(crudo[inicio:fin])
        if sys.byteorder == "big":
            enteros.byteswap()
        series[nombre] = [None if v == hueco else v / escala for v in enteros]
        inicio = fin
    return series

# Bug 149 (R3): the multisport parents whose legs are saved are left out of what sums the activities of a day.
_SIN_PADRES_CON_HIJAS = "activity_id NOT IN (SELECT activity_id FROM multisport_children_state)"

# Unit 018 (R-90, G-44): why the last sync with Garmin failed.
MOTIVOS_FALLO_SYNC = ("sesion", "limite", "conexion")

# Populate sync-state from any laps that pre-date this table (one-time migration).
_MIGRATE_LAP_SYNC_STATE = """
INSERT OR IGNORE INTO activity_lap_sync_state (activity_id, lap_count, synced_at)
SELECT activity_id, COUNT(*), '2000-01-01T00:00:00'
FROM activity_laps
GROUP BY activity_id;
"""


class DataStore:
    """Repository over a local SQLite file."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(_SCHEMA)
            conn.executescript(_MIGRATE_LAP_SYNC_STATE)

    @property
    def db_path(self) -> Path:
        """The SQLite file (unit 061: the sync opens the plans, which live in the same one)."""
        return self._db_path

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._db_path)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # -- Writes --------------------------------------------------------

    def save_activities(self, activities: list[Activity]) -> None:
        with self._connect() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO activities (activity_id, activity_date, payload) "
                "VALUES (?, ?, ?)",
                [
                    (a.activity_id, a.activity_date.isoformat(), json.dumps(a.to_dict()))
                    for a in activities
                ],
            )

    def save_daily_stats(self, stats: DailyStats) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO daily_stats (stat_date, payload) VALUES (?, ?)",
                (stats.stat_date.isoformat(), json.dumps(stats.to_dict())),
            )

    def save_sleep(self, sleep: SleepRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO sleep (sleep_date, payload) VALUES (?, ?)",
                (sleep.sleep_date.isoformat(), json.dumps(sleep.to_dict())),
            )

    def save_hrv(self, hrv: HRVRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO hrv (hrv_date, payload) VALUES (?, ?)",
                (hrv.hrv_date.isoformat(), json.dumps(hrv.to_dict())),
            )

    def save_vo2max(self, record: VO2MaxRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO vo2max (vo2max_date, payload) VALUES (?, ?)",
                (record.vo2max_date.isoformat(), json.dumps(record.to_dict())),
            )

    def save_training_readiness(self, record: TrainingReadiness) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO training_readiness (readiness_date, payload) VALUES (?, ?)",
                (record.readiness_date.isoformat(), json.dumps(record.to_dict())),
            )

    def save_training_status(self, record: TrainingStatus) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO training_status (status_date, payload) VALUES (?, ?)",
                (record.status_date.isoformat(), json.dumps(record.to_dict())),
            )

    def save_body_battery(self, record: BodyBatteryDay) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO body_battery (bb_date, payload) VALUES (?, ?)",
                (record.bb_date.isoformat(), json.dumps(record.to_dict())),
            )

    def save_spo2(self, record: SpO2Record) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO spo2 (spo2_date, payload) VALUES (?, ?)",
                (record.spo2_date.isoformat(), json.dumps(record.to_dict())),
            )

    def save_respiration(self, record: RespirationRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO respiration (respiration_date, payload) VALUES (?, ?)",
                (record.respiration_date.isoformat(), json.dumps(record.to_dict())),
            )

    def save_floors(self, record: FloorsRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO floors (floors_date, payload) VALUES (?, ?)",
                (record.floors_date.isoformat(), json.dumps(record.to_dict())),
            )

    def save_intensity_minutes(self, record: IntensityMinutes) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO intensity_minutes (intensity_date, payload) VALUES (?, ?)",
                (record.intensity_date.isoformat(), json.dumps(record.to_dict())),
            )

    def save_hydration(self, record: HydrationRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO hydration (hydration_date, payload) VALUES (?, ?)",
                (record.hydration_date.isoformat(), json.dumps(record.to_dict())),
            )

    def save_personal_records(self, records: list[PersonalRecord]) -> None:
        with self._connect() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO personal_records (record_id, payload) VALUES (?, ?)",
                [(r.record_id, json.dumps(r.to_dict())) for r in records],
            )

    def save_race_predictions(self, record: RacePrediction) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO race_predictions (prediction_date, payload) VALUES (?, ?)",
                (record.prediction_date.isoformat(), json.dumps(record.to_dict())),
            )

    def save_activity_weather(self, activity_id: str, weather: dict | None) -> None:
        """Persist weather snapshot for one activity (even if weather is None/unavailable)."""
        synced_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO activity_weather "
                "(activity_id, temp_c, apparent_temp_c, humidity_pct, wind_speed_kmh, "
                "wind_direction_deg, condition, station_name, synced_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    activity_id,
                    weather.get("temp_c") if weather else None,
                    weather.get("apparent_temp_c") if weather else None,
                    weather.get("humidity_pct") if weather else None,
                    weather.get("wind_speed_kmh") if weather else None,
                    weather.get("wind_direction_deg") if weather else None,
                    weather.get("condition") if weather else None,
                    weather.get("station_name") if weather else None,
                    synced_at,
                ),
            )

    def save_activity_laps(self, laps: list[ActivityLap]) -> None:
        with self._connect() as conn:
            conn.executemany(
                "INSERT OR REPLACE INTO activity_laps (activity_id, lap_index, payload) "
                "VALUES (?, ?, ?)",
                [(lap.activity_id, lap.lap_index, json.dumps(lap.to_dict())) for lap in laps],
            )

    def backup(self, dest: Path | str) -> dict[str, int]:
        """Write a consistent copy of the store to `dest` and verify it.

        Uses SQLite's online backup API, so it's safe while a sync is
        writing. The copy is reopened and integrity-checked — a backup
        that can't be restored is worse than none, because it looks fine.
        Returns row counts per table in the copy.
        """
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        src = sqlite3.connect(self._db_path)
        dst = sqlite3.connect(dest)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        dest.chmod(0o600)

        check = sqlite3.connect(f"file:{dest}?mode=ro", uri=True)
        try:
            result = check.execute("PRAGMA integrity_check").fetchone()[0]
            if result != "ok":
                raise RuntimeError(f"Backup {dest} failed integrity check: {result}")
            tables = [r[0] for r in check.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            )]
            return {
                t: check.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]  # noqa: S608 - names from sqlite_master
                for t in tables
            }
        finally:
            check.close()

    # -- Last sync with Garmin (unit 018, R-90, G-44) ----------------------

    def marcar_sync_ok(self, cuando: datetime) -> None:
        """A sync with Garmin ended well at `cuando` (local ISO, no time zone, to the second)."""
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO sync_estado (id, ok_en) VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET ok_en = excluded.ok_en",
                (cuando.isoformat(timespec="seconds"),),
            )

    def marcar_sync_fallo(self, cuando: datetime, motivo: str) -> None:
        """A sync failed at `cuando` because of `motivo` (sesion | limite | conexion); the last good one stays."""
        if motivo not in MOTIVOS_FALLO_SYNC:
            raise ValueError(f"unknown sync failure: {motivo!r}")
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO sync_estado (id, fallo_en, fallo_motivo) VALUES (1, ?, ?) ON CONFLICT(id) DO UPDATE "
                "SET fallo_en = excluded.fallo_en, fallo_motivo = excluded.fallo_motivo",
                (cuando.isoformat(timespec="seconds"), motivo),
            )

    def estado_sync(self) -> dict | None:
        """`{ok_en, fallo_en, fallo_motivo}` (ISO texts or None), or None if nothing was ever written down."""
        with self._connect() as conn:
            fila = conn.execute("SELECT ok_en, fallo_en, fallo_motivo FROM sync_estado WHERE id = 1").fetchone()
        if fila is None:
            return None
        return {"ok_en": fila[0], "fallo_en": fila[1], "fallo_motivo": fila[2]}

    # -- Reads -----------------------------------------------------------

    def last_synced_date(self, table: str, date_column: str) -> date | None:
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT MAX({date_column}) FROM {table}"  # noqa: S608 - fixed internal table names
            ).fetchone()
        if not row or not row[0]:
            return None
        return date.fromisoformat(row[0])

    def missing_dates(self, table: str, date_column: str, start: date, end: date) -> list[date]:
        """Dates in [start, end] not yet present in `table`."""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT {date_column} FROM {table} WHERE {date_column} BETWEEN ? AND ?",  # noqa: S608
                (start.isoformat(), end.isoformat()),
            ).fetchall()
        existing = {date.fromisoformat(r[0]) for r in rows}
        missing = []
        current = start
        while current <= end:
            if current not in existing:
                missing.append(current)
            current += timedelta(days=1)
        return missing

    def mark_laps_synced(self, activity_id: str, lap_count: int) -> None:
        """Record that lap-sync was attempted for this activity (even if 0 laps)."""
        synced_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO activity_lap_sync_state "
                "(activity_id, lap_count, synced_at) VALUES (?, ?, ?)",
                (activity_id, lap_count, synced_at),
            )

    def activity_ids_lap_synced(self) -> set[str]:
        """Return IDs of activities whose lap-sync has already been attempted."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT activity_id FROM activity_lap_sync_state"
            ).fetchall()
        return {r[0] for r in rows}

    def marcar_hijas_traidas(self, parent_id: str, n: int) -> None:
        """Bug 149 (R5): the legs of the multisport `parent_id` were brought (`n` of them); never asked again."""
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO multisport_children_state (activity_id, child_count, synced_at) "
                         "VALUES (?, ?, ?)", (parent_id, n, datetime.now(timezone.utc).isoformat()))

    def multideporte_con_hijas(self) -> set[str]:
        """Bug 149 (R5): IDs of the multisport parents whose legs were already brought."""
        with self._connect() as conn:
            rows = conn.execute("SELECT activity_id FROM multisport_children_state").fetchall()
        return {r[0] for r in rows}

    def activity_ids_with_laps(self) -> set[str]:
        """Return the set of activity_ids that already have laps stored."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT activity_id FROM activity_laps"
            ).fetchall()
        return {r[0] for r in rows}

    def activity_ids_weather_synced(self) -> set[str]:
        """Return IDs of activities whose weather-sync has already been attempted."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT activity_id FROM activity_weather"
            ).fetchall()
        return {r[0] for r in rows}

    def get_weather(self, activity_id: str) -> dict | None:
        """Return stored weather for one activity, or None if unavailable or not synced."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT temp_c, apparent_temp_c, humidity_pct, wind_speed_kmh, "
                "wind_direction_deg, condition, station_name "
                "FROM activity_weather WHERE activity_id = ?",
                (activity_id,),
            ).fetchone()
        if row is None:
            return None
        temp_c, apparent_temp_c, humidity_pct, wind_speed_kmh, wind_direction_deg, condition, station_name = row
        # All-null means the API had no weather for this activity.
        if all(v is None for v in (temp_c, humidity_pct, condition)):
            return None
        return {
            "temp_c": temp_c,
            "apparent_temp_c": apparent_temp_c,
            "humidity_pct": humidity_pct,
            "wind_speed_kmh": wind_speed_kmh,
            "wind_direction_deg": wind_direction_deg,
            "condition": condition,
            "station_name": station_name,
        }

    def get_activity_ids_by_type(self, types: tuple[str, ...]) -> list[str]:
        """Return activity IDs (newest first) whose type is one of `types`."""
        placeholders = ",".join("?" * len(types))
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT activity_id FROM activities "  # noqa: S608
                f"WHERE json_extract(payload,'$.activity_type') IN ({placeholders}) "
                f"ORDER BY activity_date DESC",
                types,
            ).fetchall()
        return [r[0] for r in rows]

    def ids_sin_cadencia_bici(self, types: tuple[str, ...]) -> list[str]:
        """Unit 093 (R-245): IDs (newest first) of the activities of `types` with some lap stored without the
        `avg_bike_cadence` key (stored before that field existed; a lap whose key is null was already asked)."""
        placeholders = ",".join("?" * len(types))
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT DISTINCT a.activity_id, a.activity_date FROM activities a "  # noqa: S608
                f"JOIN activity_laps l ON l.activity_id = a.activity_id "
                f"WHERE json_extract(a.payload,'$.activity_type') IN ({placeholders}) "
                f"AND json_type(l.payload, '$.avg_bike_cadence') IS NULL "
                f"ORDER BY a.activity_date DESC, a.activity_id DESC",
                types,
            ).fetchall()
        return [r[0] for r in rows]

    def poner_cadencia_bici(self, activity_id: str, cadencias: Mapping[int, float | None]) -> None:
        """Unit 093 (R-245): sets ONLY `avg_bike_cadence` in the payload of every stored lap of `activity_id` (by
        `lap_index`; a lap Garmin did not send gets null: it was asked). Nothing else of the payload changes."""
        with self._connect() as conn:
            indices = [r[0] for r in conn.execute(
                "SELECT lap_index FROM activity_laps WHERE activity_id = ?", (activity_id,)).fetchall()]
            conn.executemany(
                "UPDATE activity_laps SET payload = json_set(payload, '$.avg_bike_cadence', ?) "
                "WHERE activity_id = ? AND lap_index = ?",
                [(cadencias.get(i), activity_id, i) for i in indices],
            )

    # -- The detail second by second (unit 094, R-246..R-249, G-63) ----------------------------------------------------

    def guardar_detalle(self, activity_id: str, series: Mapping[str, list[float | None]]) -> None:
        """Saves the six series of one session (see `_SERIES_DETALLE`), compressed, as «traido». Only this table."""
        puntos, datos = _comprimir_detalle(series)
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO activity_detail (activity_id, estado, puntos, formato, datos, traido_en) "
                "VALUES (?, 'traido', ?, ?, ?, ?)",
                (activity_id, puntos, FORMATO_DETALLE, datos, datetime.now(timezone.utc).isoformat()),
            )

    def marcar_detalle_intentado(self, activity_id: str) -> None:
        """G-63: Garmin gave no detail (or none with HR): asked once, never again. A detail already saved stays."""
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO activity_detail (activity_id, estado, puntos, traido_en) "
                "VALUES (?, 'intentado', 0, ?)",
                (activity_id, datetime.now(timezone.utc).isoformat()),
            )

    def estado_detalle(self, activity_id: str) -> str | None:
        """'traido', 'intentado' or None (not asked yet)."""
        with self._connect() as conn:
            fila = conn.execute("SELECT estado FROM activity_detail WHERE activity_id = ?", (activity_id,)).fetchone()
        return fila[0] if fila else None

    def leer_detalle(self, activity_id: str) -> dict[str, list[float | None]] | None:
        """The six series of a session with detail, or None (not brought, or tried without success)."""
        with self._connect() as conn:
            fila = conn.execute(
                "SELECT puntos, datos FROM activity_detail WHERE activity_id = ? AND estado = 'traido'",
                (activity_id,),
            ).fetchone()
        return _descomprimir_detalle(fila[0], fila[1]) if fila else None

    def ids_sin_detalle(self, types: tuple[str, ...]) -> list[str]:
        """IDs of the sessions of `types` never asked for their detail, newest first (by day and start time)."""
        placeholders = ",".join("?" * len(types))
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT a.activity_id FROM activities a "  # noqa: S608 - only placeholders
                f"LEFT JOIN activity_detail d ON d.activity_id = a.activity_id "
                f"WHERE d.activity_id IS NULL AND json_extract(a.payload, '$.activity_type') IN ({placeholders}) "
                f"ORDER BY a.activity_date DESC, json_extract(a.payload, '$.start_time_local') DESC, "
                f"a.activity_id DESC",
                types,
            ).fetchall()
        return [r[0] for r in rows]

    def copia_detalle(self) -> str | None:
        """R-249: the path of the verified copy taken before the first refill of old sessions, or None if not yet."""
        with self._connect() as conn:
            fila = conn.execute("SELECT ruta FROM activity_detail_copia WHERE id = 1").fetchone()
        return fila[0] if fila else None

    def marcar_copia_detalle(self, ruta: Path | str) -> None:
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO activity_detail_copia (id, ruta, hecha_en) VALUES (1, ?, ?)",
                         (str(ruta), datetime.now(timezone.utc).isoformat()))

    def get_laps(self, activity_id: str) -> list[dict]:
        """Return stored laps for an activity, ordered by lap_index."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload FROM activity_laps "
                "WHERE activity_id = ? ORDER BY lap_index",
                (activity_id,),
            ).fetchall()
        return [json.loads(r[0]) for r in rows]

    def get_activity(self, activity_id: str) -> dict | None:
        """Return the stored payload for one activity, or None if not found."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM activities WHERE activity_id = ?",
                (activity_id,),
            ).fetchone()
        return json.loads(row[0]) if row else None

    def get_activities_with_laps(self, types: tuple[str, ...]) -> list[dict]:
        """Return activities of the given types (newest first), each enriched
        with a 'laps' key (empty list if none) and a 'weather' key (None if not synced)."""
        result = []
        for activity_id in self.get_activity_ids_by_type(types):
            activity = self.get_activity(activity_id)
            if activity is None:
                continue
            activity["laps"] = self.get_laps(activity_id)
            activity["weather"] = self.get_weather(activity_id)
            result.append(activity)
        return result

    def primera_fecha_actividad(self) -> date | None:
        """Unit 093 (R-240): the day of the first activity stored, or None without any."""
        with self._connect() as conn:
            (dia,) = conn.execute("SELECT MIN(activity_date) FROM activities").fetchone()
        return date.fromisoformat(dia) if dia else None

    def activities_between(self, start: date, end: date, con_padres: bool = False) -> list[dict]:
        """Payloads of the activities with `activity_date` in [start, end], oldest first.

        Bug 149 (R3): without the multisport parents whose legs are saved (`multisport_children_state`) — the legs
        already carry its time, distance and kcal, so every sum (load, kcal of exercise, hours, the day of the coach)
        would count the race twice. `con_padres=True` keeps them: only the result of a race takes the parent (R4:
        `plan.semanas`, `fitness._carreras_de`). A parent whose legs never came stays, as before."""
        filtro = "" if con_padres else f" AND {_SIN_PADRES_CON_HIJAS}"
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload FROM activities WHERE activity_date BETWEEN ? AND ?"  # noqa: S608 - fixed text
                f"{filtro} ORDER BY activity_date, activity_id",
                (start.isoformat(), end.isoformat()),
            ).fetchall()
        return [json.loads(r[0]) for r in rows]

    def daily_stats_on(self, day: date) -> dict | None:
        """Payload of the daily stats of `day`, or None if that day was never synced."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM daily_stats WHERE stat_date = ?", (day.isoformat(),)
            ).fetchone()
        return json.loads(row[0]) if row else None

    def export_all(self) -> dict:
        """Dump everything in the store, keyed by category, oldest-first."""
        def _rows(conn, sql):
            return [json.loads(r[0]) for r in conn.execute(sql).fetchall()]

        with self._connect() as conn:
            return {
                # bug 149 (R3): the daily metrics sum the kcal of the activities of each day; the parent of a
                # multisport whose legs are saved would count them twice
                "activities":          _rows(conn, f"SELECT payload FROM activities WHERE {_SIN_PADRES_CON_HIJAS} "  # noqa: S608
                                             "ORDER BY activity_date"),
                "daily_stats":         _rows(conn, "SELECT payload FROM daily_stats ORDER BY stat_date"),
                "sleep":               _rows(conn, "SELECT payload FROM sleep ORDER BY sleep_date"),
                "hrv":                 _rows(conn, "SELECT payload FROM hrv ORDER BY hrv_date"),
                "vo2max":              _rows(conn, "SELECT payload FROM vo2max ORDER BY vo2max_date"),
                "training_readiness":  _rows(conn, "SELECT payload FROM training_readiness ORDER BY readiness_date"),
                "training_status":     _rows(conn, "SELECT payload FROM training_status ORDER BY status_date"),
                "body_battery":        _rows(conn, "SELECT payload FROM body_battery ORDER BY bb_date"),
                "spo2":                _rows(conn, "SELECT payload FROM spo2 ORDER BY spo2_date"),
                "respiration":         _rows(conn, "SELECT payload FROM respiration ORDER BY respiration_date"),
                "floors":              _rows(conn, "SELECT payload FROM floors ORDER BY floors_date"),
                "intensity_minutes":   _rows(conn, "SELECT payload FROM intensity_minutes ORDER BY intensity_date"),
                "hydration":           _rows(conn, "SELECT payload FROM hydration ORDER BY hydration_date"),
                "personal_records":    _rows(conn, "SELECT payload FROM personal_records ORDER BY record_id"),
                "race_predictions":    _rows(conn, "SELECT payload FROM race_predictions ORDER BY prediction_date"),
            }
