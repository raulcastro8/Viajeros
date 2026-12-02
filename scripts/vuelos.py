"""Import scheduled direct flights into the same SQLite backup as ground timetables."""
import argparse
import json
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ENDPOINT = 'https://api.api.sh/omio/v1/search'


def offers(origin, destination, day, key):
    params = urlencode({'from': origin, 'to': destination, 'date': day, 'modes': 'flight',
                        'max_stops': 0, 'adults': 1, 'limit': 100, 'locale': 'es', 'raw': 0, 'fresh': 1})
    try:
        with urlopen(Request(ENDPOINT + '?' + params, headers={'x-api-key': key}), timeout=65) as response:
            result = json.load(response)
    except HTTPError as error:
        if error.code == 404:
            return []
        raise RuntimeError(f'API de vuelos devolvió HTTP {error.code}') from None
    data = result.get('data', result)
    if result.get('success') is False or not isinstance(data.get('trips'), list):
        raise ValueError('Respuesta inesperada del proveedor de vuelos')
    mode = (data.get('modes') or {}).get('flight') or {}
    if mode.get('status') and mode['status'] not in ('done', 'notavailable'):
        raise RuntimeError('La búsqueda de vuelos todavía no terminó')
    rows = {}
    for trip in data['trips']:
        if trip.get('mode') != 'flight' or trip.get('stops') != 0:
            continue
        segments = trip.get('segments') or []
        if len(segments) != 1:
            continue
        leg = segments[0]
        try:
            leave = datetime.fromisoformat(leg.get('departure') or trip['departure'])
            arrive = datetime.fromisoformat(leg.get('arrival') or trip['arrival'])
            duration = int((arrive - leave).total_seconds() // 60)
        except (KeyError, TypeError, ValueError):
            continue
        if leave.date().isoformat() != day or not 0 < duration < 1440:
            continue
        number = str(leg.get('service') or '')
        carrier = str(leg.get('operator') or trip.get('operator') or 'Aerolínea sin especificar')
        dep = (leg.get('from') or {}).get('name') or origin
        arr = (leg.get('to') or {}).get('name') or destination
        row = dict(departure=leave.isoformat(timespec='minutes'), arrival=arrive.isoformat(timespec='minutes'),
                   duration=duration, carrier=carrier, number=number, origin=dep, destination=arr)
        rows[(row['departure'], row['arrival'], carrier, number)] = row
    if data['trips'] and not rows:
        raise ValueError('El proveedor devolvió vuelos, pero ninguno pudo interpretarse')
    return sorted(rows.values(), key=lambda row: row['departure'])


def routes_from_env():
    value = os.getenv('VIAJEROS_RUTAS_VUELO') or 'Santander|Madrid'
    routes = []
    for line in value.splitlines():
        if not line.strip():
            continue
        parts = tuple(item.strip() for item in line.split('|'))
        if len(parts) != 2 or not all(0 < len(item) <= 80 for item in parts) or parts[0].casefold() == parts[1].casefold():
            raise ValueError('Las rutas de vuelo deben tener el formato Origen|Destino, una por línea')
        if parts not in routes:
            routes.append(parts)
    return routes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--database', type=Path, default=Path('viajeros.sqlite'))
    parser.add_argument('--output', type=Path, default=Path('horarios/vuelos.json'))
    args = parser.parse_args()
    key = os.getenv('APISH_KEY', '').strip()
    budget = min(500, max(0, int(os.getenv('VIAJEROS_MAX_CONSULTAS_VUELO') or 92)))
    today = datetime.now(ZoneInfo('Europe/Madrid')).date()
    end = today + timedelta(days=91)
    now = datetime.now(timezone.utc)
    routes = routes_from_env()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(args.database) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS flight_calendar(
            origin TEXT NOT NULL, destination TEXT NOT NULL, day TEXT NOT NULL,
            checked TEXT NOT NULL, flights TEXT NOT NULL, PRIMARY KEY(origin,destination,day)) WITHOUT ROWID""")
        saved = {(origin, destination, day): checked for origin, destination, day, checked in conn.execute(
            'SELECT origin,destination,day,checked FROM flight_calendar WHERE day BETWEEN ? AND ?',
            (today.isoformat(), end.isoformat()))}
        pending = []
        for offset in range(92):
            day = (today + timedelta(days=offset)).isoformat()
            for origin, destination in routes:
                item = (origin, destination, day)
                checked = saved.get(item)
                if checked is None or now - datetime.fromisoformat(checked) >= timedelta(days=28):
                    pending.append(item)
        pending = pending[:budget] if key else []
        with ThreadPoolExecutor(max_workers=3) as pool:
            for start in range(0, len(pending), 3):
                window = pending[start:start + 3]
                jobs = [pool.submit(offers, *item, key) for item in window]
                failures = 0
                for item, job in zip(window, jobs):
                    try:
                        rows = job.result()
                    except Exception as error:
                        failures += 1
                        print(f'{item}: se conserva la copia anterior ({type(error).__name__})')
                        continue
                    conn.execute('INSERT OR REPLACE INTO flight_calendar VALUES (?,?,?,?,?)',
                                 (*item, now.isoformat(timespec='seconds'), json.dumps(rows, ensure_ascii=False)))
                conn.commit()
                if failures == len(window):
                    break
        catalog = []
        for origin, destination in routes:
            days = {day: dict(checked=checked, flights=json.loads(rows)) for day, checked, rows in conn.execute(
                'SELECT day,checked,flights FROM flight_calendar WHERE origin=? AND destination=? AND day BETWEEN ? AND ?',
                (origin, destination, today.isoformat(), end.isoformat()))}
            catalog.append(dict(origin=origin, destination=destination, days=days))
    args.output.write_text(json.dumps(dict(configured=bool(key), routes=catalog), ensure_ascii=False), encoding='utf-8')
    print(f'Vuelos: {sum(len(route["days"]) for route in catalog)} combinaciones de ruta y fecha guardadas')


if __name__ == '__main__':
    main()
