<?php

declare(strict_types=1);

namespace DiveChat\Admin;

use DiveChat\Http\Request;

/**
 * Okres raportu dla endpointow analityki panelu PS (CHAT-T-203, Chat-163, Q255a).
 *
 * Jedno miejsce walidacji parametrow okresu i budowy warunku SQL dla czterech
 * endpointow: cost/trend, cost/by-model, conversations/top, nudge-ctr.
 *
 * Pierwszenstwo parametrow GET: all=1, potem from/to, potem days.
 *  - days   : dotychczasowe zachowanie 1:1 (clamp 1..365, domyslnie 30, warunek
 *             `kol >= NOW() - (N || ' days')::interval`), zeby stare wywolania
 *             dawaly identyczny wynik.
 *  - all    : brak dolnej granicy daty.
 *  - custom : dni kalendarzowe Europe/Warsaw, oba konce wlacznie, technicznie
 *             przedzial polotwarty [from 00:00 Warszawa, (to + 1 dzien) 00:00 Warszawa).
 *
 * Typy kolumn sa rozne i warunek obsluguje je jawnie (pomiar CHAT-T-203 KROK 1a):
 *  - TIMESTAMPTZ (divechat_conversations.started_at, divechat_nudge_events.created_at):
 *    granica = `(data::timestamp AT TIME ZONE 'Europe/Warsaw')` -> timestamptz.
 *  - TIMESTAMP bez strefy zapisywany w UTC (divechat_message_usage.created_at,
 *    DEFAULT now() w sesji Etc/UTC, zgodnosc z updated_at rozmowy 1793/1793):
 *    granica = powyzsze `AT TIME ZONE 'UTC'` -> naiwny czas UTC.
 * Oba warianty nie zaleza od ustawienia TimeZone sesji PG.
 *
 * Bledne wejscie = InvalidArgumentException z komunikatem dla HTTP 400,
 * nigdy cichy powrot do domyslnego okresu.
 */
final class DateRange
{
    public const MODE_DAYS = 'days';
    public const MODE_ALL = 'all';
    public const MODE_CUSTOM = 'custom';

    /** Kolumna TIMESTAMPTZ. */
    public const COL_TIMESTAMPTZ = 'timestamptz';
    /** Kolumna TIMESTAMP bez strefy, wartosci w UTC. */
    public const COL_TIMESTAMP_UTC = 'timestamp_utc';

    private const DEFAULT_DAYS = 30;
    private const MAX_DAYS = 365;
    private const SHOP_TZ = 'Europe/Warsaw';

    private function __construct(
        public readonly string $mode,
        public readonly ?int $days,
        public readonly ?string $from,
        public readonly ?string $to,
    ) {}

    /**
     * Tryb days bez clampu: stare wywolania CostAnalytics::trend/byModel/topConversations
     * (AdminController, panel /admin) przekazuja liczbe dni 1:1 jak przed CHAT-T-203.
     * Clamp 1..365 robi fromQuery (jak dotychczas kontrolery).
     */
    public static function days(int $days): self
    {
        return new self(self::MODE_DAYS, $days, null, null);
    }

    public static function all(): self
    {
        return new self(self::MODE_ALL, null, null, null);
    }

    /**
     * @throws \InvalidArgumentException
     */
    public static function custom(string $from, string $to): self
    {
        self::assertDate($from, 'from');
        self::assertDate($to, 'to');
        if ($from > $to) {
            throw new \InvalidArgumentException("Nieprawidłowy zakres: from ({$from}) jest późniejsze niż to ({$to}).");
        }
        return new self(self::MODE_CUSTOM, null, $from, $to);
    }

    /**
     * Rozwiazanie okresu z parametrow GET (tablica jak $_GET).
     *
     * @param array<string, mixed> $query
     * @throws \InvalidArgumentException
     */
    public static function fromQuery(array $query): self
    {
        if (array_key_exists('all', $query)) {
            $all = is_string($query['all']) ? $query['all'] : null;
            if ($all === '1') {
                return self::all();
            }
            if ($all !== '0') {
                throw new \InvalidArgumentException('Nieprawidłowy parametr all. Dozwolone: 1 (cały czas) albo 0.');
            }
        }

        $hasFrom = array_key_exists('from', $query);
        $hasTo = array_key_exists('to', $query);
        if ($hasFrom || $hasTo) {
            if (!$hasFrom || !$hasTo) {
                throw new \InvalidArgumentException('Zakres dat wymaga obu parametrów: from i to (YYYY-MM-DD).');
            }
            $from = is_string($query['from']) ? $query['from'] : '';
            $to = is_string($query['to']) ? $query['to'] : '';
            return self::custom($from, $to);
        }

        // Dotychczasowa semantyka Request::getQueryInt('days', 30) + clamp 1..365.
        $days = isset($query['days']) ? (int) $query['days'] : self::DEFAULT_DAYS;
        return self::days(max(1, min(self::MAX_DAYS, $days)));
    }

    /**
     * @throws \InvalidArgumentException
     */
    public static function fromRequest(Request $request): self
    {
        // Request nie wystawia surowej tablicy GET, a getQueryParam() ma typ zwrotny
        // string (TypeError dla `from[]=x`). Zrodlem Request::$queryParams jest $_GET
        // (Request::__construct), wiec czytamy $_GET wprost: obecnosc klucza bez
        // wartownika, wartosci tablicowe -> 400 w fromQuery (recenzja Codex, pkt 1-2).
        return self::fromQuery($_GET);
    }

    /**
     * Warunek SQL na kolumnie i jego parametry (prepared statement, `?`).
     *
     * $column to identyfikator z kodu (np. 'mu.created_at'), NIGDY wejscie uzytkownika.
     * $daysOperator: '>=' (CostAnalytics) albo '>' (AdminNudgeCtrController) — zachowuje
     * dotychczasowy warunek trybu days bajt w bajt.
     *
     * @return array{0: string, 1: list<string>}
     */
    public function condition(string $column, string $columnType, string $daysOperator = '>='): array
    {
        if (!in_array($daysOperator, ['>=', '>'], true)) {
            throw new \LogicException("Nieobslugiwany operator: {$daysOperator}");
        }
        if (!in_array($columnType, [self::COL_TIMESTAMPTZ, self::COL_TIMESTAMP_UTC], true)) {
            throw new \LogicException("Nieobslugiwany typ kolumny: {$columnType}");
        }

        return match ($this->mode) {
            self::MODE_DAYS => [
                "{$column} {$daysOperator} NOW() - (? || ' days')::interval",
                [(string) $this->days],
            ],
            self::MODE_ALL => ['TRUE', []],
            self::MODE_CUSTOM => [
                "{$column} >= " . self::boundary('(?::date)', $columnType)
                    . " AND {$column} < " . self::boundary('((?::date) + 1)', $columnType),
                [(string) $this->from, (string) $this->to],
            ],
        };
    }

    /**
     * Obiekt `range` do odpowiedzi JSON (kontrakt 2.1 CHAT-T-203).
     *
     * @return array{mode: string, days: ?int, from: ?string, to: ?string}
     */
    public function toArray(): array
    {
        return [
            'mode' => $this->mode,
            'days' => $this->days,
            'from' => $this->from,
            'to' => $this->to,
        ];
    }

    private static function boundary(string $dateExpr, string $columnType): string
    {
        $tz = "({$dateExpr}::timestamp AT TIME ZONE '" . self::SHOP_TZ . "')";
        return $columnType === self::COL_TIMESTAMP_UTC ? "({$tz} AT TIME ZONE 'UTC')" : $tz;
    }

    private static function assertDate(string $value, string $name): void
    {
        if (preg_match('/^(\d{4})-(\d{2})-(\d{2})$/', $value, $m) !== 1
            || !checkdate((int) $m[2], (int) $m[3], (int) $m[1])) {
            throw new \InvalidArgumentException("Nieprawidłowa data {$name}: '{$value}'. Wymagany format YYYY-MM-DD i istniejąca data.");
        }
    }
}
