<?php

declare(strict_types=1);

/**
 * Test DateRange (CHAT-T-203, Chat-163): walidacja okresu i granice przedzialu.
 *
 * Czesc 1 (bez bazy): walidacja fromQuery, pierwszenstwo all > from/to > days,
 * tryb days 1:1 jak dotychczas (clamp 1..365, domyslnie 30), toArray.
 *
 * Czesc 2 (LOKALNY PostgreSQL, NIE produkcja): granice dnia Warszawy dla obu typow
 * kolumn (TIMESTAMPTZ i TIMESTAMP w UTC) przy trzech ustawieniach TimeZone sesji.
 * Baza z T203_TEST_PG_DSN (domyslnie lokalny socket /tmp, baza t203_daterange).
 * Test odmawia polaczenia z hostem innym niz lokalny (bezpiecznik CHAT-T-197 STOP-1).
 *
 * Uruchomienie:
 *   createdb -h /tmp t203_daterange
 *   php standalone/tests/Admin/DateRangeTest.php
 */

require_once __DIR__ . '/../bootstrap.php';

use DiveChat\Admin\DateRange;

$passed = 0;
$failed = 0;

function assertT(string $name, bool $cond, string $detail = ''): void
{
    global $passed, $failed;
    if ($cond) {
        echo "[OK] {$name}\n";
        $passed++;
    } else {
        echo "[FAIL] {$name}" . ($detail !== '' ? " — {$detail}" : '') . "\n";
        $failed++;
    }
}

/** @return string|null komunikat wyjatku albo null gdy brak wyjatku */
function rangeError(array $q): ?string
{
    try {
        DateRange::fromQuery($q);
        return null;
    } catch (\InvalidArgumentException $e) {
        return $e->getMessage();
    }
}

// ---------------------------------------------------------------------------
// Czesc 1: walidacja
// ---------------------------------------------------------------------------

$r = DateRange::fromQuery(['from' => '2026-11-01', 'to' => '2026-11-30']);
assertT('poprawny zakres -> custom', $r->mode === 'custom' && $r->from === '2026-11-01' && $r->to === '2026-11-30');
assertT('custom toArray', $r->toArray() === ['mode' => 'custom', 'days' => null, 'from' => '2026-11-01', 'to' => '2026-11-30']);

$r = DateRange::fromQuery(['from' => '2026-10-25', 'to' => '2026-10-25']);
assertT('jednodniowy from == to -> custom', $r->mode === 'custom');

$r = DateRange::fromQuery(['from' => '2028-02-29', 'to' => '2028-02-29']);
assertT('2028-02-29 (rok przestepny) poprawna', $r->mode === 'custom');

assertT('2026-02-30 -> 400', rangeError(['from' => '2026-02-30', 'to' => '2026-03-01']) !== null);
assertT('2026-13-01 -> 400', rangeError(['from' => '2026-13-01', 'to' => '2026-12-01']) !== null);
assertT('to 2026-13-01 -> 400', rangeError(['from' => '2026-12-01', 'to' => '2026-13-01']) !== null);
assertT('from > to -> 400', rangeError(['from' => '2026-12-02', 'to' => '2026-12-01']) !== null);
assertT('tylko from -> 400', rangeError(['from' => '2026-12-01']) !== null);
assertT('tylko to -> 400', rangeError(['to' => '2026-12-01']) !== null);
assertT('pusty from= -> 400', rangeError(['from' => '', 'to' => '2026-12-01']) !== null);
assertT('format 2026-1-01 -> 400', rangeError(['from' => '2026-1-01', 'to' => '2026-12-01']) !== null);
assertT('wstrzykniecie w from -> 400', rangeError(['from' => "2026-11-01' OR '1'='1", 'to' => '2026-12-01']) !== null);
assertT('from jako tablica -> 400', rangeError(['from' => ['x'], 'to' => '2026-12-01']) !== null);
assertT('all=yes -> 400', rangeError(['all' => 'yes']) !== null);

$r = DateRange::fromQuery(['all' => '1', 'days' => '7']);
assertT('all=1 razem z days -> all', $r->mode === 'all' && $r->days === null);
assertT('all toArray', $r->toArray() === ['mode' => 'all', 'days' => null, 'from' => null, 'to' => null]);

$r = DateRange::fromQuery(['all' => '1', 'from' => 'zle', 'to' => 'zle']);
assertT('all=1 ma pierwszenstwo przed blednym from/to', $r->mode === 'all');

$r = DateRange::fromQuery(['from' => '2026-11-01', 'to' => '2026-11-30', 'days' => '7']);
assertT('from/to ma pierwszenstwo przed days', $r->mode === 'custom');

$r = DateRange::fromQuery(['all' => '0', 'days' => '7']);
assertT('all=0 -> days', $r->mode === 'days' && $r->days === 7);

// Tryb days 1:1 jak Request::getQueryInt('days', 30) + clamp 1..365.
assertT('brak parametrow -> days 30', DateRange::fromQuery([])->toArray() === ['mode' => 'days', 'days' => 30, 'from' => null, 'to' => null]);
assertT('days=90', DateRange::fromQuery(['days' => '90'])->days === 90);
assertT('days=1000 -> 365', DateRange::fromQuery(['days' => '1000'])->days === 365);
assertT('days=0 -> 1', DateRange::fromQuery(['days' => '0'])->days === 1);
assertT('days=abc -> 1 (jak (int) w getQueryInt)', DateRange::fromQuery(['days' => 'abc'])->days === 1);

// Warunek trybu days bajt w bajt jak przed zmiana (CostAnalytics '>=' i nudge '>').
[$sql, $params] = DateRange::days(30)->condition('mu.created_at', DateRange::COL_TIMESTAMP_UTC);
assertT('days: warunek CostAnalytics bez zmian', $sql === "mu.created_at >= NOW() - (? || ' days')::interval" && $params === ['30']);
[$sql, $params] = DateRange::days(30)->condition('e.created_at', DateRange::COL_TIMESTAMPTZ, '>');
assertT('days: warunek nudge bez zmian', $sql === "e.created_at > NOW() - (? || ' days')::interval" && $params === ['30']);
assertT('days() bez clampu dla starych wywolan (AdminController)', DateRange::days(1000)->days === 1000);
[$sql, $params] = DateRange::all()->condition('c.started_at', DateRange::COL_TIMESTAMPTZ);
assertT('all: warunek TRUE bez parametrow', $sql === 'TRUE' && $params === []);
[$sql, $params] = DateRange::custom('2026-11-01', '2026-11-30')->condition('c.started_at', DateRange::COL_TIMESTAMPTZ);
assertT('custom: parametry to surowe daty po walidacji', $params === ['2026-11-01', '2026-11-30']);
assertT('custom: brak <= 23:59:59', !str_contains($sql, '23:59:59') && !str_contains($sql, '<='));

// fromRequest czyta $_GET (sciezka kontrolera). Wartosci tablicowe i NUL -> 400, bez TypeError
// (recenzja Codex pkt 1-2).
function requestRangeError(array $get): ?string
{
    $_GET = $get;
    try {
        DateRange::fromRequest((new ReflectionClass(\DiveChat\Http\Request::class))->newInstanceWithoutConstructor());
        return null;
    } catch (\InvalidArgumentException $e) {
        return $e->getMessage();
    }
}
assertT('fromRequest from[]=x -> 400 (nie TypeError)', requestRangeError(['from' => ['x'], 'to' => '2026-12-01']) !== null);
assertT('fromRequest all[]=1 -> 400', requestRangeError(['all' => ['1']]) !== null);
assertT('fromRequest from=NUL-wartownik -> 400', requestRangeError(['from' => "\0absent", 'to' => '2026-12-01']) !== null);
$_GET = ['all' => '1', 'from' => ['x']];
assertT('fromRequest all=1&from[]=x -> all (pierwszenstwo)', DateRange::fromRequest((new ReflectionClass(\DiveChat\Http\Request::class))->newInstanceWithoutConstructor())->mode === 'all');
$_GET = ['days' => ['x']];
assertT('fromRequest days[]=x -> 1 dzien jak dawne (int) w getQueryInt', DateRange::fromRequest((new ReflectionClass(\DiveChat\Http\Request::class))->newInstanceWithoutConstructor())->days === 1);
$_GET = [];

// ---------------------------------------------------------------------------
// Czesc 2: granice na lokalnym PG
// ---------------------------------------------------------------------------

$dsn = getenv('T203_TEST_PG_DSN') ?: 'pgsql:host=/tmp;dbname=t203_daterange';
if (!preg_match('#host=(/tmp|localhost|127\.0\.0\.1)(;|$)#', $dsn)) {
    fwrite(STDERR, "ODMOWA: DSN nie jest lokalny ({$dsn}). Test nie laczy sie z produkcja.\n");
    exit(2);
}
$pdo = new PDO($dsn, getenv('T203_TEST_PG_USER') ?: null, null, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
$pdo->exec('DROP TABLE IF EXISTS t203_bounds');
$pdo->exec('CREATE TABLE t203_bounds (label text, tz timestamptz, naive_utc timestamp)');

// Punkty w czasie Warszawy -> zapis do obu kolumn (naive_utc = ten sam moment w UTC).
$points = [
    'from_start'        => '2026-03-29 00:00:00',      // dzien zmiany na CEST, poczatek from
    'before_from'       => '2026-03-28 23:59:59.999',
    'to_end'            => '2026-03-29 23:59:59.999',  // doba 23 h, koniec to (from=to=29.03)
    'after_to'          => '2026-03-30 00:00:00',
    'oct_from_start'    => '2026-10-25 00:00:00',      // doba 25 h
    'oct_before_from'   => '2026-10-24 23:59:59.999',
    'oct_to_end'        => '2026-10-25 23:59:59.999',
    'oct_after_to'      => '2026-10-26 00:00:00',
];
$ins = $pdo->prepare("INSERT INTO t203_bounds VALUES (?, (?::timestamp AT TIME ZONE 'Europe/Warsaw'), ((?::timestamp AT TIME ZONE 'Europe/Warsaw') AT TIME ZONE 'UTC'))");
foreach ($points as $label => $ts) {
    $ins->execute([$label, $ts, $ts]);
}
// Godzina powtorzona 25.10 (CEST -> CET): czas scienny 02:30 wystepuje dwa razy.
// Dwie rozne chwile podane jawnie w UTC (recenzja Codex pkt 5): 00:30 UTC = 02:30 CEST,
// 01:30 UTC = 02:30 CET.
$pdo->exec("INSERT INTO t203_bounds VALUES ('oct_repeated_hour', TIMESTAMPTZ '2026-10-25 00:30:00+00', TIMESTAMP '2026-10-25 00:30:00')");
$pdo->exec("INSERT INTO t203_bounds VALUES ('oct_repeated_hour_cet', TIMESTAMPTZ '2026-10-25 01:30:00+00', TIMESTAMP '2026-10-25 01:30:00')");
$st = $pdo->query("SELECT count(DISTINCT tz), min(tz AT TIME ZONE 'Europe/Warsaw')::text, max(tz AT TIME ZONE 'Europe/Warsaw')::text FROM t203_bounds WHERE label LIKE 'oct_repeated_hour%'");
$rh = $st->fetch(PDO::FETCH_NUM);
assertT('godzina powtorzona: dwie rozne chwile o tym samym czasie sciennym 02:30', (int) $rh[0] === 2 && $rh[1] === $rh[2] && str_ends_with($rh[1], '02:30:00'), json_encode($rh));

$cases = [
    ['2026-03-29', '2026-03-29', ['from_start', 'to_end']],
    ['2026-10-25', '2026-10-25', ['oct_from_start', 'oct_repeated_hour', 'oct_repeated_hour_cet', 'oct_to_end']],
    ['2026-10-24', '2026-10-26', ['oct_before_from', 'oct_from_start', 'oct_repeated_hour', 'oct_repeated_hour_cet', 'oct_to_end', 'oct_after_to']],
];

foreach (['UTC', 'Europe/Warsaw', 'America/New_York'] as $sessionTz) {
    $pdo->exec("SET TIME ZONE '{$sessionTz}'");
    foreach ($cases as [$from, $to, $expected]) {
        $range = DateRange::custom($from, $to);
        foreach (['tz' => DateRange::COL_TIMESTAMPTZ, 'naive_utc' => DateRange::COL_TIMESTAMP_UTC] as $col => $type) {
            [$cond, $params] = $range->condition($col, $type);
            $st = $pdo->prepare("SELECT label FROM t203_bounds WHERE {$cond} ORDER BY tz");
            $st->execute($params);
            $got = $st->fetchAll(PDO::FETCH_COLUMN);
            $exp = $expected;
            sort($got);
            sort($exp);
            assertT("granice {$from}..{$to} kolumna {$col} sesja {$sessionTz}", $got === $exp, 'got=' . implode(',', $got));
        }
    }
}

// Kontrola dodatnia mutanta: warunek "<= to 00:00" (bez +1 dnia) MA zgubic rekordy z dnia to.
$st = $pdo->prepare("SELECT count(*) FROM t203_bounds WHERE tz >= (?::date::timestamp AT TIME ZONE 'Europe/Warsaw') AND tz < (?::date::timestamp AT TIME ZONE 'Europe/Warsaw')");
$st->execute(['2026-03-29', '2026-03-29']);
assertT('mutant bez +1 dnia gubi dzien to (kontrola dodatnia testu granic)', (int) $st->fetchColumn() === 0);

// Kontrola dodatnia typu kolumny: fragment dla TIMESTAMPTZ zastosowany do kolumny
// TIMESTAMP w UTC przy sesji Europe/Warsaw MA dac zly zbior (test widzi pomylke typu).
$pdo->exec("SET TIME ZONE 'Europe/Warsaw'");
[$cond, $params] = DateRange::custom('2026-10-25', '2026-10-25')->condition('naive_utc', DateRange::COL_TIMESTAMPTZ);
$st = $pdo->prepare("SELECT label FROM t203_bounds WHERE {$cond}");
$st->execute($params);
$got = $st->fetchAll(PDO::FETCH_COLUMN);
sort($got);
$exp = ['oct_from_start', 'oct_repeated_hour', 'oct_repeated_hour_cet', 'oct_to_end'];
sort($exp);
assertT('mutant typu kolumny daje inny zbior (kontrola dodatnia)', $got !== $exp, 'got=' . implode(',', $got));

// Granice w liczbach: doba 29.03 = 23 h, doba 25.10 = 25 h (dla kolumny TIMESTAMPTZ).
$pdo->exec("SET TIME ZONE 'UTC'");
$st = $pdo->query("SELECT EXTRACT(EPOCH FROM (('2026-03-30'::date::timestamp AT TIME ZONE 'Europe/Warsaw') - ('2026-03-29'::date::timestamp AT TIME ZONE 'Europe/Warsaw')))/3600, EXTRACT(EPOCH FROM (('2026-10-26'::date::timestamp AT TIME ZONE 'Europe/Warsaw') - ('2026-10-25'::date::timestamp AT TIME ZONE 'Europe/Warsaw')))/3600");
$h = $st->fetch(PDO::FETCH_NUM);
assertT('doba 2026-03-29 ma 23 h, 2026-10-25 ma 25 h', (int) round((float) $h[0]) === 23 && (int) round((float) $h[1]) === 25, json_encode($h));

$pdo->exec('DROP TABLE t203_bounds');

echo "\nPASS={$passed} FAIL={$failed}\n";
exit($failed === 0 ? 0 : 1);
