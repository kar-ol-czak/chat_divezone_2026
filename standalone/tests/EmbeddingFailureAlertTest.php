<?php

declare(strict_types=1);

/**
 * CHAT-T-200: EmbeddingFailureAlert — 1 mail na epizod, przypomnienie nie częściej niż co 6 h.
 *
 * Prawdziwy SQL dedup na Railway PG, ale WYŁĄCZNIE na tabeli tymczasowej
 * pg_temp.t200_db_alerts (DDL skopiowany z sql/024, żyje tylko w tej sesji).
 * Mail = atrapa (licznik). Prawdziwa divechat_db_alerts NIE jest dotykana:
 * test liczy jej wiersze przed i po i wypada FAIL przy różnicy.
 * Gdy połączenie się zerwie, tabela tymczasowa znika i INSERT dostaje 42P01
 * (alert nie wysyła maila) — nigdy nie trafia do tabeli produkcyjnej.
 *
 * Uruchomienie (z katalogu standalone/): php tests/EmbeddingFailureAlertTest.php
 */

require_once __DIR__ . '/bootstrap.php';

// Mutant (np. dedup bez warunku 6 h, test MA wypaść FAIL): T200_MUTANT_ALERT=/tmp/...php
$mutant = getenv('T200_MUTANT_ALERT');
if (is_string($mutant) && $mutant !== '') {
    require_once $mutant;
    echo "MUTANT: {$mutant}\n";
}

use DiveChat\Chat\SettingsStore;
use DiveChat\Database\PostgresConnection;
use DiveChat\Usage\EmbeddingFailureAlert;
use GuzzleHttp\Exception\ClientException;
use GuzzleHttp\Psr7\Request;
use GuzzleHttp\Psr7\Response;

$envFile = dirname(__DIR__, 2) . '/.env';
foreach (file($envFile, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) as $line) {
    if (str_starts_with(trim($line), '#') || !str_contains($line, '=')) {
        continue;
    }
    [$key, $val] = explode('=', $line, 2);
    $key = trim($key);
    if (!isset($_ENV[$key])) {
        $_ENV[$key] = trim(trim($val), "\"'");
    }
}

$passed = 0;
$failed = 0;

function check(string $name, bool $condition, string $detail = ''): void
{
    global $passed, $failed;
    if ($condition) {
        echo "[OK] {$name}\n";
        $passed++;
    } else {
        echo "[FAIL] {$name}" . ($detail !== '' ? " — {$detail}" : '') . "\n";
        $failed++;
    }
}

const TEMP_TABLE = 'pg_temp.t200_db_alerts';

$db = PostgresConnection::getInstance();
$realBefore = (int) $db->fetchOne('SELECT count(*) AS n FROM public.divechat_db_alerts')['n'];

$db->query('CREATE TEMP TABLE t200_db_alerts (
    id            SERIAL PRIMARY KEY,
    alert_window  TIMESTAMPTZ NOT NULL,
    db_target     VARCHAR(20) NOT NULL,
    sqlstate      VARCHAR(10),
    driver_code   INTEGER,
    error_excerpt TEXT,
    mail_ok       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (alert_window, db_target)
)');
$isTemp = $db->fetchOne("SELECT n.nspname LIKE 'pg_temp%' AS t FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                         WHERE c.oid = 'pg_temp.t200_db_alerts'::regclass");
if (($isTemp['t'] ?? false) !== true) {
    fwrite(STDERR, "STOP: tabela testowa nie jest tymczasowa\n");
    exit(2);
}

$mails = [];
$mailResult = true;
$mailer = static function (string $to, string $subject, string $body, string $headers) use (&$mails, &$mailResult): bool {
    $mails[] = ['to' => $to, 'subject' => $subject, 'body' => $body];
    return $mailResult;
};
$alert = new EmbeddingFailureAlert($db, new SettingsStore(), TEMP_TABLE, $mailer);

$e429 = new ClientException(
    'Client error: `POST https://api.openai.com/v1/embeddings` resulted in a `429 Too Many Requests` response: '
        . '{"error":{"message":"You exceeded your current quota","code":"insufficient_quota"}} Bearer sk-proj-ABCDEFGH12345678',
    new Request('POST', 'https://api.openai.com/v1/embeddings'),
    new Response(429),
);
$rows = static fn() => $db->fetchAll('SELECT id, driver_code, error_excerpt, mail_ok FROM ' . TEMP_TABLE . ' ORDER BY id');

try {
    echo "\n=== 1. pierwszy błąd epizodu → mail ===\n";
    check('maybeAlert = true', $alert->maybeAlert($e429) === true);
    check('1 mail', count($mails) === 1, 'mails=' . count($mails));
    $r = $rows();
    check('1 wiersz, driver_code 429, mail_ok', count($r) === 1 && (int) $r[0]['driver_code'] === 429 && $r[0]['mail_ok'] === true, json_encode($r));
    check('excerpt bez tokenu', !str_contains($r[0]['error_excerpt'] ?? '', 'ABCDEFGH') && str_contains($r[0]['error_excerpt'] ?? '', '[REDACTED]'),
        (string) ($r[0]['error_excerpt'] ?? ''));
    check('temat z kodem błędu', str_contains($mails[0]['subject'] ?? '', 'http=429'), (string) ($mails[0]['subject'] ?? ''));
    check('treść bez tokenu', !str_contains($mails[0]['body'] ?? '', 'ABCDEFGH'));
    check('adres z ustawień lub .env', filter_var($mails[0]['to'] ?? '', FILTER_VALIDATE_EMAIL) !== false);

    echo "\n=== 2. kolejne błędy w tym samym epizodzie → bez maila ===\n";
    $second = $alert->maybeAlert($e429);
    $third = $alert->maybeAlert($e429);
    check('maybeAlert = false (2x)', $second === false && $third === false);
    check('nadal 1 mail, 1 wiersz', count($mails) === 1 && count($rows()) === 1);

    echo "\n=== 3. awaria trwa 7 h → przypomnienie ===\n";
    $db->query('UPDATE ' . TEMP_TABLE . " SET created_at = created_at - INTERVAL '7 hours', alert_window = alert_window - INTERVAL '7 hours'");
    check('maybeAlert = true', $alert->maybeAlert($e429) === true);
    check('2 maile, 2 wiersze', count($mails) === 2 && count($rows()) === 2);

    echo "\n=== 4. ostatni mail 5 h temu, nowe okno 6 h → NIE (odstęp < 6 h) ===\n";
    $db->query('DELETE FROM ' . TEMP_TABLE);
    $db->query('INSERT INTO ' . TEMP_TABLE . " (alert_window, db_target, created_at)
                VALUES (NOW() - INTERVAL '6 hours', ?, NOW() - INTERVAL '5 hours')", [EmbeddingFailureAlert::DB_TARGET]);
    $mailsBefore = count($mails);
    check('maybeAlert = false', $alert->maybeAlert($e429) === false);
    check('bez nowego maila', count($mails) === $mailsBefore);

    echo "\n=== 5. wpis innego celu (pgsql) nie blokuje alertu embeddingu ===\n";
    $db->query('DELETE FROM ' . TEMP_TABLE);
    $db->query('INSERT INTO ' . TEMP_TABLE . " (alert_window, db_target) VALUES (to_timestamp(floor(EXTRACT(EPOCH FROM NOW()) / 21600) * 21600), 'pgsql')");
    check('maybeAlert = true', $alert->maybeAlert($e429) === true);

    echo "\n=== 6. mail() = false → mail_ok = FALSE ===\n";
    $db->query('DELETE FROM ' . TEMP_TABLE);
    $mailResult = false;
    check('maybeAlert = true (próba wysyłki)', $alert->maybeAlert($e429) === true);
    $r = $rows();
    check('mail_ok = false', count($r) === 1 && $r[0]['mail_ok'] === false, json_encode($r));
    $mailResult = true;

    echo "\n=== 7. brak tabeli dedup → false, bez maila, bez wyjątku ===\n";
    $broken = new EmbeddingFailureAlert($db, new SettingsStore(), 'pg_temp.t200_missing', $mailer);
    $mailsBefore = count($mails);
    check('maybeAlert = false', $broken->maybeAlert($e429) === false);
    check('bez maila', count($mails) === $mailsBefore);

    echo "\n=== 8a. brak adresu (ani w ustawieniach, ani w .env) → bez maila, mail_ok = FALSE, log ===\n";
    $db->query('DELETE FROM ' . TEMP_TABLE);
    $savedEmail = $_ENV['DIVECHAT_COST_ALERT_EMAIL'] ?? null;
    unset($_ENV['DIVECHAT_COST_ALERT_EMAIL'], $_SERVER['DIVECHAT_COST_ALERT_EMAIL']);
    $settingsEmail = null;
    try {
        $settingsEmail = (new SettingsStore())->get('protect_cost_alert_email', null);
    } catch (\Throwable) {
    }
    if ($settingsEmail !== null) {
        echo "(pominięte: protect_cost_alert_email ustawiony w bazie)\n";
    } else {
        $mailsBefore = count($mails);
        check('maybeAlert = true', $alert->maybeAlert($e429) === true);
        check('bez maila', count($mails) === $mailsBefore);
        $r = $rows();
        check('mail_ok = false', count($r) === 1 && $r[0]['mail_ok'] === false, json_encode($r));
    }
    if ($savedEmail !== null) {
        $_ENV['DIVECHAT_COST_ALERT_EMAIL'] = $savedEmail;
    }

    echo "\n=== 8. niedozwolona nazwa tabeli → wyjątek w konstruktorze ===\n";
    try {
        new EmbeddingFailureAlert($db, new SettingsStore(), 'x; DROP TABLE y', $mailer);
        check('rzuca', false);
    } catch (\InvalidArgumentException) {
        check('rzuca InvalidArgumentException', true);
    }
} finally {
    $db->query('DROP TABLE IF EXISTS pg_temp.t200_db_alerts');
    $realAfter = (int) $db->fetchOne('SELECT count(*) AS n FROM public.divechat_db_alerts')['n'];
    check("prawdziwa divechat_db_alerts bez zmian ({$realBefore} → {$realAfter})", $realBefore === $realAfter);
}

echo "\n=== WYNIK: {$passed} OK, {$failed} FAIL ===\n";
exit($failed === 0 ? 0 : 1);
