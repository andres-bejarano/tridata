#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")" || exit 1

# Unidad 117 (G-76, R-345, R-346): ninguna carpeta escrita. Sin entorno, el log y las
# exportaciones quedan en la carpeta de este script, esté donde esté. `tridata` sale de
# TRIDATA (el servicio la rellena al instalarse; vacía cuenta como no dada), después de
# .venv/bin/tridata de esta carpeta y después del PATH. Los tests cambian todo esto (un
# `tridata` falso, log y exports en una carpeta temporal) para ejecutar el script de verdad.
#
# Unidad 156 (R-461): DATOS_DIR separa el código de los datos de la persona. El servicio corre el script del
# checkout de código y deja el log, las exportaciones y el diario de déficit (deficit/, que va en la copia) en
# DATOS_DIR. LOG y EXPORTS_DIR, si se dan, mandan sobre DATOS_DIR; sin nada, todo en la carpeta del script.
# (Se lee con «-» y sin «:»: vacía cuenta como no dada, igual que TRIDATA.)
RAIZ="$(pwd -P)"
DATOS_DIR="${DATOS_DIR-}"
if [ -n "$DATOS_DIR" ]; then
    LOG="${LOG:-$DATOS_DIR/sync.log}"
    EXPORTS_DIR="${EXPORTS_DIR:-$DATOS_DIR/exports}"
else
    DATOS_DIR="$RAIZ"
fi
LOG="${LOG:-$RAIZ/sync.log}"
EXPORTS_DIR="${EXPORTS_DIR:-$RAIZ/exports}"
TRIDATA="${TRIDATA:-}"
if [ -z "$TRIDATA" ] && [ -x "$RAIZ/.venv/bin/tridata" ]; then
    TRIDATA="$RAIZ/.venv/bin/tridata"
fi
if [ -z "$TRIDATA" ]; then
    TRIDATA="$(command -v tridata || true)"
fi
if [ -z "$TRIDATA" ]; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') No encuentro tridata (ni TRIDATA, ni $RAIZ/.venv/bin/tridata, ni en el PATH):" \
        "reinstala la rutina con el entorno de TriData activado (README, paso 5). No se ha hecho nada." >> "$LOG"
    exit 1
fi
EXPORT="$EXPORTS_DIR/garmin_export.md"
METRICS="$EXPORTS_DIR/metrics.md"
RUNNING="$EXPORTS_DIR/running.md"
CYCLING="$EXPORTS_DIR/cycling.md"
SWIMMING="$EXPORTS_DIR/swimming.md"
GYM="$EXPORTS_DIR/gym.md"
PMC="$EXPORTS_DIR/pmc.md"
NUTRICION="$EXPORTS_DIR/nutricion.md"

# --- Barrido amplio automático -------------------------------------------
# En vez de un segundo script/timer semanal separado, esta misma corrida
# diaria decide si "toca" revalidar ~45 días (en vez de la ventana corta de
# siempre) comparando hoy con la fecha del último barrido amplio exitoso,
# guardada en WIDE_MARKER. Así un solo script cubre ambos casos y no hace
# falta acordarse de nada por separado.
WIDE_DAYS=45
WIDE_INTERVAL_DAYS=7
WIDE_MARKER="${WIDE_MARKER:-${HOME}/.tridata/last_wide_sync}"

# --- Reintentos ante fallos transitorios de login ------------------------
# El login a Garmin ha fallado varias veces con "Failed to retrieve social
# profile" sin relación con la contraseña (el mismo intento minutos/horas
# después funciona) — reintentamos antes de rendirnos. Esto también evita
# que un barrido amplio pierda su única oportunidad de la semana por un
# hipo pasajero: si falla incluso tras los reintentos, no se actualiza
# WIDE_MARKER y se vuelve a intentar en la pasada de la hora siguiente (o
# mañana, pasadas las 14:00).
#
# Unidad 018 (G-6, G-45): la espera se dobla en cada intento (60 s y 120 s). Si
# `tridata sync` sale con 75, Garmin está limitando las peticiones (un 429): la
# base pasa a RATE_LIMIT_DELAY_SECONDS (300 s y 600 s). Nunca más de 3 inicios
# de sesión por pasada; la pasada siguiente es una hora después (el timer).
MAX_ATTEMPTS=3
RETRY_DELAY_SECONDS="${RETRY_DELAY_SECONDS:-60}"
RATE_LIMIT_DELAY_SECONDS="${RATE_LIMIT_DELAY_SECONDS:-300}"
RATE_LIMIT_EXIT=75
# Unit 030 (G-48): `tridata sync` exits with 76 when the «Actualizar Garmin» button of the app is syncing (the lock
# ~/.tridata/sync.lock). It does not start a second one: it is said here and retried like any passing failure.
EN_MARCHA_EXIT=76
RETRY_MESSAGE="se reintenta en la próxima hora (hasta las 14:00)"

run_step() {
    local label="$1"; shift
    local attempt=1
    local code wait base
    while true; do
        code=0
        "$@" >> "$LOG" 2>&1 || code=$?
        if [ "$code" -eq 0 ]; then
            if [ "$attempt" -gt 1 ]; then
                echo "$label OK (intento $attempt/$MAX_ATTEMPTS)" >> "$LOG"
            else
                echo "$label OK" >> "$LOG"
            fi
            return 0
        fi
        echo "$label FAILED en intento $attempt/$MAX_ATTEMPTS" >> "$LOG"
        if [ "$attempt" -ge "$MAX_ATTEMPTS" ]; then
            return 1
        fi
        base="$RETRY_DELAY_SECONDS"
        if [ "$code" -eq "$RATE_LIMIT_EXIT" ]; then
            base="$RATE_LIMIT_DELAY_SECONDS"
        fi
        wait=$(( base * (1 << (attempt - 1)) ))
        if [ "$code" -eq "$RATE_LIMIT_EXIT" ]; then
            echo "$label: Garmin limita las peticiones (429), espero $wait s" >> "$LOG"
        elif [ "$code" -eq "$EN_MARCHA_EXIT" ]; then
            echo "$label: ya hay una sincronización con Garmin en marcha (el botón de la app), se reintenta en $wait s" >> "$LOG"
        fi
        attempt=$((attempt + 1))
        sleep "$wait"
    done
}

# --- nutricion.md (unidad 015) ------------------------------------------
# Rehace entero exports/nutricion.md desde la base (no habla con Garmin).
# Se llama dos veces: tras la copia de seguridad, para que exista aunque
# Garmin falle, y al final, ya con el gasto real del día cerrado.
export_nutricion() {
    if "$TRIDATA" export-nutricion --out "$NUTRICION" >> "$LOG" 2>&1; then
        echo "export-nutricion OK" >> "$LOG"
        return 0
    else
        local code=$?
        echo "export-nutricion FAILED (exit $code)" >> "$LOG"
        return "$code"
    fi
}

# --- Reintento el mismo día (unidad 018, R-92) ---------------------------
# El timer lanza esta rutina cada hora en punto de 08:00 a 14:00. ROUTINE_MARKER
# guarda «AAAA-MM-DD copia» cuando la copia de seguridad sale bien y
# «AAAA-MM-DD hecha» al escribir «Done.». Si hoy ya está hecha, una línea y
# fuera, sin llamar a `tridata`; si hoy ya hay copia, no se repite (así los
# reintentos no se comen las 14 copias que se guardan). `--forzar` corre siempre.
ROUTINE_MARKER="${ROUTINE_MARKER:-$HOME/.tridata/last_routine}"
TODAY="$(date '+%Y-%m-%d')"
FORZAR=false
if [ "${1:-}" = "--forzar" ]; then
    FORZAR=true
fi
routine_state=""
if [ -s "$ROUTINE_MARKER" ]; then
    read -r marker_day marker_state < "$ROUTINE_MARKER" || true
    if [ "${marker_day:-}" = "$TODAY" ]; then
        routine_state="${marker_state:-}"
    fi
fi
mark_routine() {
    mkdir -p "$(dirname "$ROUTINE_MARKER")"
    echo "$TODAY $1" > "$ROUTINE_MARKER"
}
if [ "$FORZAR" = false ] && [ "$routine_state" = "hecha" ]; then
    echo "Rutina ya hecha hoy ($TODAY): nada que hacer" >> "$LOG"
    exit 0
fi

echo "=== $(date '+%Y-%m-%d %H:%M:%S') ===" >> "$LOG"

# --- Copia de seguridad, antes de tocar nada -----------------------------
# Copia verificada de la base de datos (y del diario de déficit, que no se
# puede volver a bajar de Garmin), guardando 14. Unidad 104: sin destino, con
# TRIDATA_DOCS en .env va comprimida a su tridata-backup/ (como mucho un
# borrado al día; nunca una credencial); sin ella, o sin la carpeta montada,
# a ~/.tridata/backups/. La línea del log no lleva la ruta.
# Va antes del sync para que un sync que estropee algo no arrastre también
# la copia. Si falla, se avisa pero no se bloquea el resto (y se vuelve a
# intentar en el reintento de la hora siguiente).
if [ "$FORZAR" = false ] && [ "$routine_state" = "copia" ]; then
    echo "backup: ya hecha hoy" >> "$LOG"
else
    BACKUP_EXTRAS=()
    for f in "$DATOS_DIR/deficit/deficit.md" "$DATOS_DIR/deficit/grafica_peso_deficit.html"; do
        [ -f "$f" ] && BACKUP_EXTRAS+=(--extra "$f")
    done
    if "$TRIDATA" backup "${BACKUP_EXTRAS[@]}" >> "$LOG" 2>&1; then
        echo "backup OK" >> "$LOG"
        mark_routine copia
    else
        echo "backup FAILED (exit $?) — se sigue con el sync" >> "$LOG"
    fi
fi

# Antes del sync y sin depender de él: si falla, se avisa y se sigue.
export_nutricion || echo "export-nutricion: se sigue con el sync" >> "$LOG"

# ¿Toca barrido amplio hoy?
do_wide=false
days_since=""
if [ ! -s "$WIDE_MARKER" ]; then
    do_wide=true
else
    last_wide=$(cat "$WIDE_MARKER")
    if days_since=$(( ( $(date -u +%s) - $(date -u -d "$last_wide" +%s 2>/dev/null || echo 0) ) / 86400 )); then
        if [ "$days_since" -ge "$WIDE_INTERVAL_DAYS" ]; then
            do_wide=true
        fi
    else
        do_wide=true
    fi
fi

if [ "$do_wide" = true ]; then
    echo "Barrido amplio: sí (revalidate-days=$WIDE_DAYS)" >> "$LOG"
    if run_step "sync (wide)" "$TRIDATA" sync --revalidate-days "$WIDE_DAYS"; then
        mkdir -p "$(dirname "$WIDE_MARKER")"
        date -u '+%Y-%m-%d' > "$WIDE_MARKER"
    else
        echo "sync (wide) FAILED tras $MAX_ATTEMPTS intentos — $RETRY_MESSAGE" >> "$LOG"
        exit 1
    fi
else
    echo "Barrido amplio: no (último hace $days_since día(s); toca cada $WIDE_INTERVAL_DAYS)" >> "$LOG"
    if ! run_step "sync" "$TRIDATA" sync; then
        echo "sync FAILED tras $MAX_ATTEMPTS intentos — $RETRY_MESSAGE" >> "$LOG"
        exit 1
    fi
fi

if "$TRIDATA" export --format markdown --out "$EXPORT" >> "$LOG" 2>&1; then
    echo "export OK" >> "$LOG"
else
    echo "export FAILED (exit $?)" >> "$LOG"
    exit 1
fi

if ! run_step "sync --laps" "$TRIDATA" sync --laps; then
    echo "sync --laps FAILED tras $MAX_ATTEMPTS intentos" >> "$LOG"
    exit 1
fi

if ! run_step "sync --weather" "$TRIDATA" sync --weather; then
    echo "sync --weather FAILED tras $MAX_ATTEMPTS intentos" >> "$LOG"
    exit 1
fi

# --- Zapatillas: los km con las carreras de Garmin (unidad 103, R6) -------
# Cada carrera nueva que trajo el sync suma a su zapatilla según el plan del
# día (G-67) o se queda para preguntar. Contar dos veces no cambia nada. Si
# falla, se apunta y la rutina SIGUE (se vuelve a contar mañana o al abrir
# Fitness u Hoy).
if ! run_step "zapatillas" "$TRIDATA" zapatillas; then
    echo "zapatillas FAILED tras $MAX_ATTEMPTS intentos — se sigue con la rutina (se cuenta al abrir la app o mañana)" >> "$LOG"
fi

# --- Zapatillas de Strava (unidad 102, R-286, R-290) ----------------------
# Una lectura de solo lectura de las zapatillas en activo y sus km. Sin
# TRIDATA_STRAVA_CLIENTE o sin haber conectado Strava en Ajustes, `tridata
# strava` lo dice en una línea y sale bien (se salta). Si Strava falla, los km
# de antes se quedan con su fecha, el motivo queda apuntado y la rutina SIGUE:
# no se marca como fallida ni se repite la rutina por esto (se lee mañana).
if ! run_step "strava" "$TRIDATA" strava; then
    echo "strava FAILED tras $MAX_ATTEMPTS intentos — se sigue con la rutina (se vuelve a leer mañana)" >> "$LOG"
fi

if "$TRIDATA" export-metrics --out "$METRICS" >> "$LOG" 2>&1; then
    echo "export-metrics OK" >> "$LOG"
else
    echo "export-metrics FAILED (exit $?)" >> "$LOG"
    exit 1
fi

if "$TRIDATA" export-running --out "$RUNNING" >> "$LOG" 2>&1; then
    echo "export-running OK" >> "$LOG"
else
    echo "export-running FAILED (exit $?)" >> "$LOG"
    exit 1
fi

if "$TRIDATA" export-cycling --out "$CYCLING" >> "$LOG" 2>&1; then
    echo "export-cycling OK" >> "$LOG"
else
    echo "export-cycling FAILED (exit $?)" >> "$LOG"
    exit 1
fi

if "$TRIDATA" export-swimming --out "$SWIMMING" >> "$LOG" 2>&1; then
    echo "export-swimming OK" >> "$LOG"
else
    echo "export-swimming FAILED (exit $?)" >> "$LOG"
    exit 1
fi

if "$TRIDATA" export-gym --out "$GYM" >> "$LOG" 2>&1; then
    echo "export-gym OK" >> "$LOG"
else
    echo "export-gym FAILED (exit $?)" >> "$LOG"
    exit 1
fi

if "$TRIDATA" export-pmc --out "$PMC" --chart >> "$LOG" 2>&1; then
    echo "export-pmc OK" >> "$LOG"
else
    echo "export-pmc FAILED (exit $?)" >> "$LOG"
    exit 1
fi

# Otra vez al final, ya con lo que el sync acaba de cerrar.
if ! export_nutricion; then
    exit 1
fi

echo "Done." >> "$LOG"
mark_routine hecha
