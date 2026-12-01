<?php

declare(strict_types=1);

namespace DiveChat\Usage;

use DiveChat\AI\EmbeddingService;
use DiveChat\Chat\SettingsStore;
use DiveChat\Config;
use DiveChat\Database\PostgresConnection;

/**
 * Alert mailowy: embedding zapytania (OpenAI) nie dziala (CHAT-T-200).
 *
 * Przy bledzie embeddingu narzedzia przechodza na tryb leksykalny
 * (search_products: FTS + trigram, get_expert_knowledge: FTS w locie), wiec czat
 * dziala, ale z gorsza trafnoscia. Ten alert robi z tej degradacji awarie GLOSNA.
 *
 * Wolany przez EmbeddingService przy KAZDYM nieudanym getEmbedding (callback
 * wpiety w public/index.php). Ewaluacja modeli tworzy EmbeddingService bez
 * callbacku, wiec nie pisze do bazy i nie wysyla maili.
 *
 * Stan dedup w ISTNIEJACEJ tabeli divechat_db_alerts (mig 024, wzorzec
 * DbHealthAlert), db_target = 'openai_embed'. Regula:
 *  - mail tylko gdy dla tego celu NIE MA wpisu z ostatnich 6 h (NOT EXISTS),
 *    czyli pierwszy blad epizodu wysyla mail, a przy trwajacej awarii kolejny
 *    mail (przypomnienie) idzie najwczesniej po 6 h;
 *  - wyscig rownoleglych workerow w tym samym oknie rozstrzyga
 *    UNIQUE (alert_window, db_target) + ON CONFLICT DO NOTHING, okno = 6 h.
 * Nowy epizod rozpoczety w ciagu 6 h od poprzedniego maila NIE dostaje
 * osobnego maila (traktowany jak ciag dalszy), slad zostaje w error_log.
 *
 * NIGDY nie rzuca. mail() false -> mail_ok = FALSE w wierszu + error_log.
 * Adres: jak DbHealthAlert (protect_cost_alert_email -> .env
 * DIVECHAT_COST_ALERT_EMAIL), bez adresu na sztywno: brak adresu = error_log.
 */
final class EmbeddingFailureAlert
{
    public const DB_TARGET = 'openai_embed';

    /** Minimalny odstep miedzy mailami [s] (6 h). Rowniez szerokosc okna dedup. */
    private const REMIND_SECONDS = 21600;

    private readonly string $table;

    /** @var \Closure(string, string, string, string): bool */
    private readonly \Closure $mailer;

    /**
     * @param string $table tabela dedup; inna niz domyslna WYLACZNIE w testach (tabela tymczasowa)
     * @param (\Closure(string, string, string, string): bool)|null $mailer null = mail()
     */
    public function __construct(
        private readonly PostgresConnection $db,
        private readonly SettingsStore $settingsStore,
        string $table = 'divechat_db_alerts',
        ?\Closure $mailer = null,
    ) {
        if (preg_match('/^[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)?$/', $table) !== 1) {
            throw new \InvalidArgumentException("Niedozwolona nazwa tabeli: {$table}");
        }
        $this->table = $table;
        $this->mailer = $mailer ?? static fn(string $to, string $subject, string $body, string $headers): bool
            => @mail($to, $subject, $body, $headers);
    }

    /**
     * Zapis dedup + mail, gdy to pierwszy blad od 6 h. NIGDY nie rzuca.
     * Zwraca true, gdy ten wywolujacy wyslal (lub probowal wyslac) mail.
     */
    public function maybeAlert(\Throwable $e): bool
    {
        try {
            return $this->doAlert($e);
        } catch (\Throwable $inner) {
            error_log('[EmbeddingFailureAlert] blad sciezki alertu: ' . $inner->getMessage());
            return false;
        }
    }

    private function doAlert(\Throwable $e): bool
    {
        $reason = EmbeddingService::describeFailure($e);
        $excerpt = self::sanitizeMessage($e->getMessage());
        $window = self::REMIND_SECONDS;

        try {
            $row = $this->db->fetchOne(
                "INSERT INTO {$this->table}
                    (alert_window, db_target, sqlstate, driver_code, error_excerpt, mail_ok)
                 SELECT to_timestamp(floor(EXTRACT(EPOCH FROM NOW()) / {$window}) * {$window}),
                        ?, NULL, ?, ?, TRUE
                 WHERE NOT EXISTS (
                     SELECT 1 FROM {$this->table}
                     WHERE db_target = ? AND created_at > NOW() - INTERVAL '{$window} seconds'
                 )
                 ON CONFLICT (alert_window, db_target) DO NOTHING
                 RETURNING id",
                [self::DB_TARGET, EmbeddingService::httpStatus($e), $excerpt, self::DB_TARGET],
            );
        } catch (\Throwable $insertEx) {
            // Bez dedup NIE wysylamy (ryzyko zasypania skrzynki). [EMBED-DOWN] juz w logu.
            error_log('[EmbeddingFailureAlert] dedup insert failed: ' . $insertEx->getMessage());
            return false;
        }

        if ($row === null) {
            return false; // mail w tym epizodzie juz poszedl (mniej niz 6 h temu)
        }
        $alertId = (int) $row['id'];

        $alertEmail = $this->resolveAlertEmail();
        if ($alertEmail === null) {
            error_log('[EMBED-DOWN] brak adresu alertu (protect_cost_alert_email, DIVECHAT_COST_ALERT_EMAIL), mail nie wyslany');
            $this->markMailFailed($alertId);
            return true;
        }

        $subject = "[DiveChat][EMBED-DOWN] Embedding OpenAI niedostepny ({$reason})";
        $body = "Czat nie moze policzyc embeddingu zapytania (OpenAI text-embedding-3-large).\n\n"
            . 'Czas:      ' . date('Y-m-d H:i:s') . "\n"
            . "Blad:      {$reason}\n"
            . "Excerpt:   {$excerpt}\n\n"
            . "Skutek dla klienta: czat dziala w trybie awaryjnym.\n"
            . "  - search_products: tylko tory FTS + trigram (bez 3 torow semantycznych), trafnosc nizsza.\n"
            . "  - get_expert_knowledge: dopasowanie slow kluczowych zamiast wyszukiwania semantycznego.\n\n"
            . "Najczestsza przyczyna: brak srodkow na koncie OpenAI (HTTP 429 insufficient_quota).\n"
            . "Dedup: kolejny mail najwczesniej za 6 h, i tylko jesli awaria trwa.\n"
            . "Diagnoza: error_log na chat.divezone.pl (prefiksy [EMBED-DOWN], [EMBED-FALLBACK]).\n"
            . "Kontekst: CHAT-T-200.\n";
        $headers = "From: noreply@divezone.pl\r\n"
            . "Content-Type: text/plain; charset=UTF-8\r\n";

        $ok = ($this->mailer)($alertEmail, $subject, $body, $headers);
        if (!$ok) {
            error_log('[EmbeddingFailureAlert] mail() returned false for alert to ' . $alertEmail);
            $this->markMailFailed($alertId);
        }

        return true;
    }

    private function markMailFailed(int $alertId): void
    {
        try {
            $this->db->query("UPDATE {$this->table} SET mail_ok = FALSE WHERE id = ?", [$alertId]);
        } catch (\Throwable $e) {
            error_log('[EmbeddingFailureAlert] mail_ok update failed: ' . $e->getMessage());
        }
    }

    /** Ten sam porzadek zrodel co DbHealthAlert, ale bez adresu awaryjnego na sztywno. */
    private function resolveAlertEmail(): ?string
    {
        try {
            $raw = $this->settingsStore->get('protect_cost_alert_email', null);
            if (is_string($raw) && filter_var($raw, FILTER_VALIDATE_EMAIL) !== false) {
                return $raw;
            }
        } catch (\Throwable $e) {
            error_log('[EmbeddingFailureAlert] settings read failed (fallback .env): ' . $e->getMessage());
        }

        $envVal = Config::get('DIVECHAT_COST_ALERT_EMAIL');
        if (is_string($envVal) && filter_var($envVal, FILTER_VALIDATE_EMAIL) !== false) {
            return $envVal;
        }

        return null;
    }

    /**
     * Komunikat bledu do logu, maila i error_excerpt: bez tokenow i hasel, max 240 znakow.
     * Guzzle nie wkleja naglowka Authorization do komunikatu, filtr jest defensywny.
     */
    public static function sanitizeMessage(string $raw): string
    {
        $cleaned = preg_replace(
            [
                '/Bearer\s+[A-Za-z0-9._\-]+/i',
                '/\bsk-[A-Za-z0-9_\-]{8,}/',
                '/(password|pwd|api[_-]?key)\s*[=:]\s*["\']?[^\s"\',;)]+/i',
            ],
            ['Bearer [REDACTED]', 'sk-[REDACTED]', '$1=[REDACTED]'],
            $raw,
        ) ?? $raw;

        return mb_substr(preg_replace('/\s+/', ' ', $cleaned) ?? $cleaned, 0, 240);
    }
}
