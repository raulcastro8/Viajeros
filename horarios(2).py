"""Generate daily direct-journey timetables from published GTFS feeds."""
import argparse
import csv
import io
import json
import re
import sqlite3
import tempfile
import zlib
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
from zoneinfo import ZoneInfo
from shutil import copyfileobj

SOURCES = {
    'renfe': ('https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip', 'Renfe'),
    'alsa': ('https://mobilitydatabase.org/feeds/gtfs/mdb-2825', 'ALSA'),
    'flix': ('https://gtfs.gis.flix.tech/gtfs_generic_eu.zip', 'FlixBus / FlixTrain'),
}
WEEK = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')


def rows(feed, name):
    if name + '.txt' not in feed.namelist():
        return
    with feed.open(name + '.txt') as file:
        for row in csv.DictReader(io.TextIOWrapper(file, encoding='utf-8-sig', newline='')):
            yield {key.strip(): value.strip() for key, value in row.items() if key is not None}


def service_days(feed, days):
    calendar = [(day.strftime('%Y%m%d'), WEEK[day.weekday()]) for day in days]
    service = defaultdict(set)
    for row in rows(feed, 'calendar'):
        for raw, weekday in calendar:
            if row['start_date'] <= raw <= row['end_date'] and row[weekday] == '1':
                service[row['service_id']].add(raw)
    wanted = {day.strftime('%Y%m%d') for day in days}
    for row in rows(feed, 'calendar_dates'):
        if row['date'] not in wanted:
            continue
        dates = service[row['service_id']]
        if row['exception_type'] == '1':
            dates.add(row['date'])
        elif row['exception_type'] == '2':
            dates.discard(row['date'])
    return service


def minutes(value):
    hour, minute, _ = map(int, value.split(':'))
    return hour * 60 + minute


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def build(key, archive, output, days):
    directory = output / key
    directory.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive) as feed:
        agency = {r.get('agency_id', ''): r for r in rows(feed, 'agency')}
        route = {r['route_id']: r for r in rows(feed, 'routes')}
        stops = list(rows(feed, 'stops'))
        index = {r['stop_id']: i for i, r in enumerate(stops)}
        dates = service_days(feed, days)
        trips = {r['trip_id']: r for r in rows(feed, 'trips') if dates[r['service_id']]}
        times = defaultdict(list)
        for row in rows(feed, 'stop_times'):
            trip = row['trip_id']
            if trip not in trips or row['stop_id'] not in index or not row['departure_time'] or not row['arrival_time']:
                continue
            flags = int(row.get('pickup_type') != '1') + 2 * int(row.get('drop_off_type') != '1')
            times[trip].append((int(row['stop_sequence']), index[row['stop_id']], minutes(row['departure_time']), minutes(row['arrival_time']), flags))

        patterns = defaultdict(set)
        for trip, schedule in times.items():
            if len(schedule) < 2:
                continue
            info = trips[trip]
            current = route.get(info['route_id'], {})
            company = current.get('agency_id', '')
            operator = agency.get(company) or next(iter(agency.values()))
            if key == 'renfe':
                mode, name = 'train', 'Renfe'
            elif key == 'alsa':
                mode, name = 'bus', 'ALSA'
            elif company == 'FLIXTRAIN-eu' or current.get('route_type') == '2':
                mode, name = 'train', 'FlixTrain'
            else:
                mode, name = 'bus', 'FlixBus'
            code = info.get('trip_short_name') or current.get('route_short_name', '')
            schedule = tuple(item[1:] for item in sorted(schedule))
            pattern = (mode, name, code, operator['agency_timezone'], schedule)
            for day in dates[info['service_id']]:
                patterns[day].add(pattern)

        write_json(directory / 'stops.json', [[r['stop_name'], r.get('stop_timezone', '')] for r in stops])
        for day, schedules in patterns.items():
            write_json(directory / (day + '.json'), sorted(schedules))
        return sorted(patterns)


def sync(conn, key, directory, synced_at):
    stops = (directory / 'stops.json').read_text(encoding='utf-8')
    entries = sorted(directory.glob('????????.json'))
    if not entries:
        raise ValueError('El proveedor no publicó servicios en la ventana de consulta')
    with conn:
        row = conn.execute('INSERT INTO snapshot(source, synced_at, stops) VALUES (?, ?, ?)',
                           (key, synced_at, stops))
        snapshot = row.lastrowid
        first, last = entries[0].stem, entries[-1].stem
        conn.execute('DELETE FROM calendar WHERE source=? AND day BETWEEN ? AND ?', (key, first, last))
        for entry in entries:
            conn.execute('INSERT INTO calendar VALUES (?, ?, ?, ?)',
                         (key, entry.stem, snapshot, zlib.compress(entry.read_bytes())))
        conn.execute('DELETE FROM snapshot WHERE id NOT IN (SELECT DISTINCT snapshot FROM calendar)')


def publish(conn, output, days, failed):
    output.mkdir(parents=True, exist_ok=True)
    desired = {date.strftime('%Y%m%d'): date for date in days}
    manifest = {}
    for key, (_, name) in SOURCES.items():
        directory = output / key
        directory.mkdir(exist_ok=True)
        rows = list(conn.execute(
            """SELECT day, snapshot, payload FROM calendar WHERE source=? AND day BETWEEN ? AND ?
               ORDER BY day""", (key, min(desired), max(desired))))
        known = {day: (snapshot, payload) for day, snapshot, payload in rows}
        info = manifest[key] = {'name': name, 'days': [], 'estimates': {}, 'stations': {}, 'lastImportFailed': key in failed}
        if not rows:
            continue
        end = rows[-1][0]
        weekday_samples = {}
        cutoff = datetime.strptime(end, '%Y%m%d').date() - timedelta(days=13)
        for day in known:
            if desired[day] >= cutoff:
                weekday_samples[desired[day].weekday()] = day
        published = {}
        for day, date in desired.items():
            reference = day if day in known else weekday_samples.get(date.weekday()) if day > end else None
            if reference is None:
                continue
            snapshot, payload = known[reference]
            if reference == day:
                (directory / (day + '.json')).write_bytes(zlib.decompress(payload))
            else:
                info['estimates'][day] = reference
            info['days'].append(day)
            info['stations'][day] = str(snapshot)
            if snapshot not in published:
                updated, stops = conn.execute('SELECT synced_at, stops FROM snapshot WHERE id=?', (snapshot,)).fetchone()
                (directory / ('stops-' + str(snapshot) + '.json')).write_text(stops, encoding='utf-8')
                published[snapshot] = updated
        info['updated'] = max(published.values())
        info['publishedThrough'] = end
        baseline_start = days[2]
        baseline_end = baseline_start + timedelta(days=13)
        info['baseline'] = [day for day in known if baseline_start <= desired[day] <= baseline_end]
    if all(not item['days'] for item in manifest.values()):
        raise SystemExit('Sin datos de origen y sin copia válida. Se conserva la publicación anterior.')
    write_json(output / 'index.json', manifest)


def download_source(key, url, archive):
    if key == 'alsa':
        with urlopen(url, timeout=30) as response:
            page = response.read().decode('utf-8')
        versions = re.findall(r'https://files\.mobilitydatabase\.org/mdb-2825/mdb-2825-([0-9]{12})/mdb-2825-\1\.zip', page)
        if not versions:
            raise ValueError('Mobility Database no ha publicado una descarga de ALSA')
        version = max(versions)
        url = f'https://files.mobilitydatabase.org/mdb-2825/mdb-2825-{version}/mdb-2825-{version}.zip'
    with urlopen(url, timeout=60) as response, archive.open('wb') as destination:
        copyfileobj(response, destination)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--archives', type=Path, default=Path('/tmp/viajeros-feeds'))
    parser.add_argument('--output', type=Path, default=Path('horarios'))
    parser.add_argument('--database', type=Path, default=Path('viajeros.sqlite'))
    parser.add_argument('--days', type=int, default=92)
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--reuse', action='store_true', help='Publica la copia existente sin descargar')
    args = parser.parse_args()
    args.archives.mkdir(parents=True, exist_ok=True)
    today = datetime.now(ZoneInfo('Europe/Madrid')).date()
    days = [today + timedelta(days=i) for i in range(-2, args.days + 1)]
    conn = sqlite3.connect(args.database)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS snapshot(
            id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL, synced_at TEXT NOT NULL, stops TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS calendar(
            source TEXT NOT NULL, day TEXT NOT NULL, snapshot INTEGER NOT NULL REFERENCES snapshot(id),
            payload BLOB NOT NULL, PRIMARY KEY(source, day)) WITHOUT ROWID;
        PRAGMA foreign_keys=ON;
    """)
    synced_at = datetime.now(timezone.utc).isoformat(timespec='seconds')
    failed = set()
    if not args.reuse:
        for key, (url, _) in SOURCES.items():
            archive = args.archives / (key + '.zip')
            try:
                if not args.offline:
                    download_source(key, url, archive)
                with tempfile.TemporaryDirectory() as work:
                    directory = Path(work)
                    days_saved = build(key, archive, directory, days)
                    sync(conn, key, directory / key, synced_at)
                    print(key, len(days_saved), days_saved[0], days_saved[-1])
            except Exception as error:
                print(key, type(error).__name__, str(error))
                failed.add(key)
    publish(conn, args.output, days, failed)
    conn.execute('VACUUM')
    conn.close()


if __name__ == '__main__':
    main()
