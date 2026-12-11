<?php
/**
 * DiveChatPeriod — okres raportu w zakladkach Analityka, Atrybucja i CTR zachety
 * panelu PS (CHAT-T-203, Chat-163, decyzja Karola Q255a).
 *
 * Jedno miejsce rozwiazania okresu dla trzech zakladek: wejscie GET -> okres,
 * parametry dla backendu, warunek SQL Atrybucji. Klasa nie zalezy od kontekstu
 * panelu (bez Context, Tools, Db), wiec da sie ja uruchomic i sprawdzic poza
 * przegladarka. PHP 7.2 (bez typed properties, enum, match).
 *
 * Parametry GET:
 *  - range_mode = days | all | custom   (brak = zachowanie sprzed CHAT-T-203)
 *  - days       = 7 | 30 | 90           (tylko przy range_mode=days)
 *  - date_from, date_to = YYYY-MM-DD    (tylko przy range_mode=custom)
 * Parametry nieuzywane w danym trybie sa ignorowane. Nazwy `period` NIE uzywamy:
 * w Analityce to granularnosc trendu (daily|weekly|monthly).
 *
 * Bez range_mode: dotychczasowe zachowanie 1:1 (days z whitelisty 7/30/90, wartosc
 * spoza listy wraca do 30), zeby stare linki dzialaly tak jak przed zmiana.
 * Z range_mode: bledne wejscie = kod bledu (widoczny komunikat w panelu), bez cichego
 * powrotu do 30.
 *
 * Atrybucja: orders.date_add to DATETIME w czasie sciennym Europe/Warsaw (pomiar
 * CHAT-T-203 KROK 1b: PS_TIMEZONE=Europe/Warsaw, PHP sklepu pisze date('Y-m-d H:i:s'),
 * MySQL time_zone=SYSTEM CET/CEST). Zakres = przedzial polotwarty
 * [date_from 00:00:00, (date_to + 1 dzien) 00:00:00) na naiwnym DATETIME.
 * Do SQL trafia wylacznie data po walidacji, sformatowana przez kod.
 */

if (!defined('_PS_VERSION_')) {
    exit;
}

class DiveChatPeriod
{
    const MODE_DAYS   = 'days';
    const MODE_ALL    = 'all';
    const MODE_CUSTOM = 'custom';

    const DEFAULT_DAYS = 30;

    const ERR_BAD_MODE      = 'bad_mode';
    const ERR_BAD_DAYS      = 'bad_days';
    const ERR_MISSING_DATE  = 'missing_date';
    const ERR_BAD_DATE_FROM = 'bad_date_from';
    const ERR_BAD_DATE_TO   = 'bad_date_to';
    const ERR_FROM_AFTER_TO = 'from_after_to';

    /** @var string */
    public $mode;
    /** @var int|null */
    public $days;
    /** @var string|null YYYY-MM-DD po walidacji */
    public $dateFrom;
    /** @var string|null YYYY-MM-DD po walidacji */
    public $dateTo;
    /** @var string|null kod bledu (ERR_*) albo null */
    public $error;
    /** @var string surowe wejscie, tylko do ponownego wypelnienia formularza (escapowane przy renderze) */
    public $rawFrom = '';
    /** @var string */
    public $rawTo = '';

    /**
     * @return int[]
     */
    public static function allowedDays()
    {
        return array(7, 30, 90);
    }

    /**
     * @param array $get tablica parametrow GET (np. $_GET albo zestaw testowy)
     * @return DiveChatPeriod
     */
    public static function fromInput(array $get)
    {
        $p = new self();
        $p->rawFrom = isset($get['date_from']) && is_string($get['date_from']) ? $get['date_from'] : '';
        $p->rawTo   = isset($get['date_to']) && is_string($get['date_to']) ? $get['date_to'] : '';

        if (!isset($get['range_mode']) || $get['range_mode'] === '') {
            // Zachowanie sprzed CHAT-T-203 (stare linki): whitelist, fallback 30.
            $days = isset($get['days']) ? (int) $get['days'] : self::DEFAULT_DAYS;
            if (!in_array($days, self::allowedDays(), true)) {
                $days = self::DEFAULT_DAYS;
            }
            $p->mode = self::MODE_DAYS;
            $p->days = $days;
            return $p;
        }

        $mode = is_string($get['range_mode']) ? $get['range_mode'] : '';

        if ($mode === self::MODE_DAYS) {
            $p->mode = self::MODE_DAYS;
            $raw = isset($get['days']) && is_string($get['days']) ? $get['days'] : '';
            if (preg_match('/^\d{1,3}$/', $raw) === 1 && in_array((int) $raw, self::allowedDays(), true)) {
                $p->days = (int) $raw;
            } else {
                $p->error = self::ERR_BAD_DAYS;
            }
            return $p;
        }

        if ($mode === self::MODE_ALL) {
            $p->mode = self::MODE_ALL;
            return $p;
        }

        if ($mode === self::MODE_CUSTOM) {
            $p->mode = self::MODE_CUSTOM;
            if ($p->rawFrom === '' || $p->rawTo === '') {
                $p->error = self::ERR_MISSING_DATE;
                return $p;
            }
            if (!self::isValidDate($p->rawFrom)) {
                $p->error = self::ERR_BAD_DATE_FROM;
                return $p;
            }
            if (!self::isValidDate($p->rawTo)) {
                $p->error = self::ERR_BAD_DATE_TO;
                return $p;
            }
            if (strcmp($p->rawFrom, $p->rawTo) > 0) {
                $p->error = self::ERR_FROM_AFTER_TO;
                return $p;
            }
            $p->dateFrom = $p->rawFrom;
            $p->dateTo   = $p->rawTo;
            return $p;
        }

        $p->mode  = self::MODE_DAYS;
        $p->error = self::ERR_BAD_MODE;
        return $p;
    }

    /**
     * @return bool
     */
    public function isValid()
    {
        return $this->error === null;
    }

    /**
     * Parametry okresu dla backendu (kontrakt CHAT-T-203 2.1): days=N | all=1 | from&to.
     * Wolac tylko dla poprawnego okresu.
     *
     * @return array
     */
    public function backendParams()
    {
        $this->assertValid();
        if ($this->mode === self::MODE_ALL) {
            return array('all' => '1');
        }
        if ($this->mode === self::MODE_CUSTOM) {
            return array('from' => $this->dateFrom, 'to' => $this->dateTo);
        }
        return array('days' => (int) $this->days);
    }

    /**
     * Fragment query string dla backendu, np. "days=30", "all=1", "from=...&to=...".
     *
     * @return string
     */
    public function backendQuery()
    {
        return http_build_query($this->backendParams(), '', '&');
    }

    /**
     * Parametry GET panelu odtwarzajace ten okres (link do konkretnego okresu).
     *
     * @return array
     */
    public function panelParams()
    {
        $this->assertValid();
        if ($this->mode === self::MODE_ALL) {
            return array('range_mode' => self::MODE_ALL);
        }
        if ($this->mode === self::MODE_CUSTOM) {
            return array('range_mode' => self::MODE_CUSTOM, 'date_from' => $this->dateFrom, 'date_to' => $this->dateTo);
        }
        return array('range_mode' => self::MODE_DAYS, 'days' => (int) $this->days);
    }

    /**
     * Warunek SQL Atrybucji na kolumnie DATETIME (czas scienny sklepu).
     * $column to identyfikator z kodu (np. 'o.date_add'), NIGDY wejscie uzytkownika.
     * Tryb days = warunek sprzed CHAT-T-203 bajt w bajt. Tryb all = '' (bez warunku).
     *
     * @param string $column
     * @return string
     */
    public function attributionCondition($column)
    {
        $this->assertValid();
        if ($this->mode === self::MODE_ALL) {
            return '';
        }
        if ($this->mode === self::MODE_CUSTOM) {
            return $column . " >= '" . self::formatDayStart($this->dateFrom, 0) . "'"
                . ' AND ' . $column . " < '" . self::formatDayStart($this->dateTo, 1) . "'";
        }
        return $column . ' >= DATE_SUB(NOW(), INTERVAL ' . (int) $this->days . ' DAY)';
    }

    /**
     * Pelne zapytanie Atrybucji (CHAT-T-146, ADR-124) z warunkiem okresu. Kontroler i test
     * KROK 4 uzywaja tej samej metody, wiec sprawdzane jest dokladnie to, co wykona panel.
     *
     * @param string $prefix _DB_PREFIX_
     * @param int $idLang
     * @return string
     */
    public function attributionSql($prefix, $idLang)
    {
        $cond = $this->attributionCondition('o.date_add');
        return 'SELECT a.id_order, a.chat_session_id, a.attribution_type, a.conversation_last_at,'
             . ' o.reference, o.total_paid, o.date_add AS order_date, o.current_state,'
             . ' osl.name AS stan_platnosci, os.paid AS czy_oplacone'
             . ' FROM `' . $prefix . 'divechat_order_attribution` a'
             . ' JOIN `' . $prefix . 'orders` o ON a.id_order = o.id_order'
             . ' LEFT JOIN `' . $prefix . 'order_state` os ON o.current_state = os.id_order_state'
             . ' LEFT JOIN `' . $prefix . 'order_state_lang` osl ON os.id_order_state = osl.id_order_state'
             . ' AND osl.id_lang = ' . (int) $idLang
             . ($cond !== '' ? ' WHERE ' . $cond : '')
             . ' ORDER BY o.date_add DESC';
    }

    /**
     * @param string $value
     * @return bool
     */
    public static function isValidDate($value)
    {
        if (!is_string($value) || preg_match('/^(\d{4})-(\d{2})-(\d{2})$/', $value, $m) !== 1) {
            return false;
        }
        return checkdate((int) $m[2], (int) $m[3], (int) $m[1]);
    }

    /**
     * "YYYY-MM-DD 00:00:00" dla daty po walidacji przesunietej o $plusDays dni
     * (arytmetyka na dacie kalendarzowej w UTC, bez wplywu DST).
     *
     * @param string $date
     * @param int $plusDays
     * @return string
     */
    private static function formatDayStart($date, $plusDays)
    {
        $dt = DateTime::createFromFormat('!Y-m-d', $date, new DateTimeZone('UTC'));
        if ($plusDays !== 0) {
            $dt->modify('+' . (int) $plusDays . ' day');
        }
        return $dt->format('Y-m-d') . ' 00:00:00';
    }

    private function assertValid()
    {
        if ($this->error !== null) {
            throw new LogicException('DiveChatPeriod: okres niepoprawny (' . $this->error . ')');
        }
    }
}
