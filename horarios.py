"""Generate daily direct-journey timetables from published GTFS feeds."""
import argparse
import csv
import io
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
from shutil import copyfileobj

SOURCES = {
    'renfe': ('https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip', 'Renfe'),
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--archives', type=Path, default=Path('/tmp/viajeros-feeds'))
    parser.add_argument('--output', type=Path, default=Path('horarios'))
    parser.add_argument('--days', type=int, default=60)
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    args.archives.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).date()
    days = [today + timedelta(days=i) for i in range(-2, args.days + 1)]
    manifest = {}
    for key, (url, name) in SOURCES.items():
        archive = args.archives / (key + '.zip')
        try:
            if not args.offline:
                with urlopen(url, timeout=60) as response, archive.open('wb') as destination:
                    copyfileobj(response, destination)
            manifest[key] = {'name': name, 'days': build(key, archive, args.output, days)}
            print(key, len(manifest[key]['days']), 'days')
        except Exception as error:
            print(key, type(error).__name__, str(error))
            manifest[key] = {'name': name, 'days': [], 'unavailable': True}
    if all(not item['days'] for item in manifest.values()):
        raise SystemExit('No timetables generated')
    write_json(args.output / 'index.json', manifest)


if __name__ == '__main__':
    main()
