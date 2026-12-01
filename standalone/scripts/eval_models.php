<?php

declare(strict_types=1);

/**
 * CHAT-T-197 (ADR-142 z notami 1 i 2): ewaluacja modelu czatu na PEŁNEJ ścieżce ChatService.
 *
 * Bez zapisu do tabel czatu (EvalConversationStore / EvalUsageSink / EvalDbFailureAlerter),
 * bez narzędzi ze skutkiem zewnętrznym (EvalToolPolicy, fail-closed), z twardym budżetem
 * rezerwowanym przed KAŻDĄ próbą HTTP (EvalBudget). Ustawienia panelu czytane RAZ (SELECT)
 * i zamrożone, podmieniony wyłącznie model_primary.
 *
 * Tryby:
 *   next-turn   (główny, teacher-forced): każda tura klienta osobno, historia = archiwalna
 *               historia rozmowy do tej tury.
 *   continuous  (pomocniczy, Q242a): archiwalne pytania klienta, historia asystenta
 *               z odpowiedzi TEGO SAMEGO modelu w tym biegu.
 * Warianty:
 *   normal | no-tools (mutant KROK 6.5: model bez narzędzi) | strip-thinking (mutant KROK 3).
 *
 * Użycie (z katalogu standalone/, PHP 8.4+):
 *   php scripts/eval_models.php --model claude-sonnet-5 \
 *       --sample ../_diag_local/eval_models/sample_main.json \
 *       --out ../_diag_local/eval_models/run_sonnet5_a.jsonl --max-usd 40 \
 *       [--mode next-turn|continuous] [--variant normal|no-tools|strip-thinking] \
 *       [--conv-ids 12,34] [--limit-conv N] [--run-label A] \
 *       [--mysql-host 127.0.0.1 --mysql-port 13306]   # MySQL sklepu przez tunel SSH (read-only)
 *       [--effort low|medium|high]  # TYLKO test KROK 3; bieg ewaluacyjny = effort z panelu
 *       [--sleep-ms 1500]  # przerwa między turami: klucz Anthropic jest WSPÓLNY z produkcją (te same limity)
 *
 * Wyjście: JSONL (nagłówek biegu + rekord na turę), flush po każdej turze, wznawialne
 * (tury już zapisane są pomijane). Stan budżetu: <out>.budget.json.
 * Kody wyjścia: 0 OK, 2 złe argumenty, 3 budżet przekroczony (stan zapisany), 4 błąd startu.
 * Wyniki zawierają rozmowy klientów: katalog _diag_local/eval_models/ jest w .gitignore.
 */

ini_set('serialize_precision', '-1'); // jak public/index.php (CHAT-T-118)

require_once dirname(__DIR__) . '/vendor/autoload.php';

use DiveChat\AI\EmbeddingService;
use DiveChat\Chat\ChatService;
use DiveChat\Config;
use DiveChat\Database\PostgresConnection;
use DiveChat\Enum\AIModel;
use DiveChat\Eval\EvalBudget;
use DiveChat\Eval\EvalBudgetExceeded;
use DiveChat\Eval\EvalConversationStore;
use DiveChat\Eval\EvalDbFailureAlerter;
use DiveChat\Eval\EvalHttpLog;
use DiveChat\Eval\EvalLoopCollector;
use DiveChat\Eval\EvalPricing;
use DiveChat\Eval\EvalProviderFactory;
use DiveChat\Eval\EvalSettingsSource;
use DiveChat\Eval\EvalToolPolicy;
use DiveChat\Eval\EvalUsageSink;

const PANEL_KEYS_IN_HEADER = ['model_primary', 'model_escalation', 'reasoning_effort', 'max_tokens', 'temperature', 'emoji_enabled', 'knowledge_gap_threshold'];

function fail(int $code, string $msg): never
{
    fwrite(STDERR, "[eval_models] {$msg}\n");
    exit($code);
}

$opts = getopt('', ['model:', 'sample:', 'out:', 'max-usd:', 'mode:', 'variant:', 'conv-ids:', 'limit-conv:', 'run-label:', 'mysql-host:', 'mysql-port:', 'effort:', 'sleep-ms:']);
foreach (['model', 'sample', 'out', 'max-usd'] as $required) {
    if (empty($opts[$required])) {
        fail(2, "brak --{$required}");
    }
}
$modelId = (string) $opts['model'];
$mode = (string) ($opts['mode'] ?? 'next-turn');
$variant = (string) ($opts['variant'] ?? 'normal');
$maxUsd = (float) $opts['max-usd'];
$outPath = (string) $opts['out'];
$samplePath = (string) $opts['sample'];
$runLabel = (string) ($opts['run-label'] ?? '');
$sleepMs = max(0, (int) ($opts['sleep-ms'] ?? 1500));

if (!in_array($mode, ['next-turn', 'continuous'], true)) {
    fail(2, "zły --mode {$mode}");
}
if (!in_array($variant, ['normal', 'no-tools', 'strip-thinking'], true)) {
    fail(2, "zły --variant {$variant}");
}
$aiModel = AIModel::tryFrom($modelId);
if ($aiModel === null || $aiModel->provider() !== 'claude') {
    fail(2, "model {$modelId} spoza enuma albo nie Claude (zakres ADR-142 nota 1)");
}
if ($maxUsd <= 0) {
    fail(2, '--max-usd musi być dodatnie');
}

$basePath = dirname(__DIR__);
Config::load($basePath);
// MySQL sklepu: na serwerze localhost, lokalnie przez tunel SSH (user tylko SELECT).
// MysqlConnection czyta $_ENV leniwie przy pierwszym użyciu, więc nadpisanie tu wystarcza.
if (!empty($opts['mysql-host'])) {
    $_ENV['DB_HOST'] = (string) $opts['mysql-host'];
}
if (!empty($opts['mysql-port'])) {
    $_ENV['DB_PORT'] = (string) $opts['mysql-port'];
}

$pricing = EvalPricing::fromConfig($basePath . '/config/eval_model_prices.php');
if (!$pricing->has($modelId)) {
    fail(4, "brak stawek {$modelId} w config/eval_model_prices.php");
}
$policy = EvalToolPolicy::fromConfig($basePath . '/config/eval_tool_policy.php');

$sample = json_decode((string) @file_get_contents($samplePath), true);
if (!is_array($sample) || !isset($sample['conversations'])) {
    fail(2, "zły plik próbki {$samplePath}");
}
$conversations = $sample['conversations'];
if (!empty($opts['conv-ids'])) {
    $ids = array_map('intval', explode(',', (string) $opts['conv-ids']));
    $conversations = array_values(array_filter($conversations, static fn(array $c): bool => in_array((int) $c['conversation_id'], $ids, true)));
}
if (!empty($opts['limit-conv'])) {
    $conversations = array_slice($conversations, 0, (int) $opts['limit-conv']);
}

// Ustawienia panelu: jeden SELECT, zamrożone na cały bieg (bez zapisu FileCache SettingsStore).
$panel = [];
foreach (PostgresConnection::getInstance()->fetchAll('SELECT key, value FROM divechat_settings ORDER BY key') as $row) {
    $panel[$row['key']] = json_decode($row['value'], true);
}
$effortOverride = isset($opts['effort']) ? (string) $opts['effort'] : null;
if ($effortOverride !== null && !in_array($effortOverride, ['minimal', 'low', 'medium', 'high', 'xhigh', 'max'], true)) {
    fail(2, "zły --effort {$effortOverride}");
}
$settingsSource = new EvalSettingsSource($panel, $modelId, $effortOverride);

// Rejestr: produkcyjny config/tools.php → polityka (fail-closed) → kontrola naruszeń.
$blockedLog = [];
$onBlocked = static function (string $name, array $params) use (&$blockedLog): void {
    $blockedLog[] = ['tool' => $name, 'arguments' => $params];
};
try {
    $registerTools = require $basePath . '/config/tools.php';
    $productionRegistry = $registerTools(new EmbeddingService());
    $registry = $policy->buildRegistry($productionRegistry, $onBlocked, $variant === 'no-tools');
} catch (\Throwable $e) {
    fail(4, 'rejestr narzędzi: ' . $e->getMessage());
}
$violations = $policy->violations($registry);
if ($violations !== []) {
    fail(4, 'naruszenia rejestru ewaluacyjnego: ' . implode('; ', $violations));
}

$budget = EvalBudget::load($maxUsd, $outPath . '.budget.json');
$httpLog = new EvalHttpLog();
$factory = new EvalProviderFactory($budget, $pricing, $httpLog, $variant === 'strip-thinking');

// Wznowienie: tury już zapisane w pliku wyników.
$done = [];
if (is_file($outPath)) {
    foreach (file($outPath, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) as $line) {
        $rec = json_decode($line, true);
        if (($rec['type'] ?? '') === 'turn') {
            $done[$rec['conversation_id'] . ':' . $rec['turn_index']] = true;
        }
    }
}
$out = fopen($outPath, 'ab');
$write = static function (array $record) use ($out): void {
    fwrite($out, json_encode($record, JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE) . "\n");
    fflush($out);
};

$gitHead = trim((string) @shell_exec('git -C ' . escapeshellarg($basePath) . ' rev-parse --short HEAD 2>/dev/null'));
$runId = date('Ymd\THis') . '_' . $modelId . '_' . $mode . '_' . $variant . ($runLabel !== '' ? '_' . $runLabel : '');
if ($done === []) {
    $write([
        'type' => 'run_header',
        'run_id' => $runId,
        'model' => $modelId,
        'mode' => $mode,
        'variant' => $variant,
        'run_label' => $runLabel,
        'sample_file' => basename($samplePath),
        'sample_sha256' => hash_file('sha256', $samplePath),
        'sample_kind' => $sample['kind'] ?? null,
        'conversations' => count($conversations),
        'panel_settings_frozen' => array_intersect_key($panel, array_flip(PANEL_KEYS_IN_HEADER)),
        'effort_override' => $effortOverride,
        'sleep_ms' => $sleepMs,
        'eval_tools' => array_map(static fn(array $d): string => $d['name'] . ':' . ($policy->classOf($d['name']) ?? '?'), $registry->getToolDefinitions()),
        'max_usd' => $maxUsd,
        'git_head' => $gitHead,
        'php' => PHP_VERSION,
        'started_at' => date('c'),
    ]);
}

/**
 * @return list<array{index: int, content: string}> tury klienta (indeks w archiwalnych messages)
 */
function userTurns(array $messages): array
{
    $turns = [];
    foreach ($messages as $i => $m) {
        if (($m['role'] ?? '') === 'user' && is_string($m['content'] ?? null)) {
            $turns[] = ['index' => $i, 'content' => $m['content']];
        }
    }
    return $turns;
}

/** Pierwsza archiwalna odpowiedź tekstowa asystenta po turze klienta (kontekst dla sędziego). */
function archivalAnswer(array $messages, int $userIndex): ?string
{
    for ($i = $userIndex + 1, $n = count($messages); $i < $n; $i++) {
        $role = $messages[$i]['role'] ?? '';
        if ($role === 'user') {
            return null;
        }
        if ($role === 'assistant' && empty($messages[$i]['tool_calls']) && is_string($messages[$i]['content'] ?? null) && $messages[$i]['content'] !== '') {
            return $messages[$i]['content'];
        }
    }
    return null;
}

$exitCode = 0;
$turnsRun = 0;
try {
    foreach ($conversations as $conv) {
        $convId = (int) $conv['conversation_id'];
        $messages = $conv['messages'];
        $turns = userTurns($messages);
        $history = []; // tryb continuous: historia z odpowiedzi tego modelu
        $broken = null;
        $doneInConv = count(array_filter(array_keys($turns), static fn(int $k): bool => isset($done[$convId . ':' . $k])));
        if ($mode === 'continuous' && $doneInConv > 0 && $doneInConv < count($turns)) {
            // Historii modelu z przerwanego biegu nie ma w pamięci — reszty tur nie da się uczciwie odtworzyć.
            $broken = 'wznowienie w środku rozmowy w trybie continuous';
        }

        foreach ($turns as $k => $turn) {
            if (isset($done[$convId . ':' . $k])) {
                continue;
            }
            if ($broken !== null) {
                $write(['type' => 'turn', 'run_id' => $runId, 'conversation_id' => $convId, 'stratum' => $conv['stratum'] ?? null, 'turn_index' => $k, 'skipped' => $broken]);
                continue;
            }

            $historyForTurn = $mode === 'next-turn' ? array_slice($messages, 0, $turn['index']) : $history;
            $sessionId = "eval-{$convId}-{$k}";
            $store = new EvalConversationStore($sessionId, $historyForTurn);
            $sink = new EvalUsageSink($pricing);
            $alerter = new EvalDbFailureAlerter();
            $collector = new EvalLoopCollector();
            $httpLog->reset();
            $blockedLog = [];

            $service = new ChatService($factory, $registry, $store, $settingsSource, $sink, $alerter, $collector);

            $t0 = microtime(true);
            $result = null;
            $error = null;
            try {
                $result = $service->handle($sessionId, $turn['content'], null);
            } catch (EvalBudgetExceeded $e) {
                throw $e;
            } catch (\Throwable $e) {
                $error = get_class($e) . ': ' . substr($e->getMessage(), 0, 2000);
            }
            $totalMs = (int) round((microtime(true) - $t0) * 1000);

            $costs = array_map(static fn(array $c): array => $c['cost_usd'], $sink->calls);
            $sumCost = static fn(string $k): float => array_sum(array_column($costs, $k));

            $write([
                'type' => 'turn',
                'run_id' => $runId,
                'model' => $modelId,
                'mode' => $mode,
                'variant' => $variant,
                'conversation_id' => $convId,
                'stratum' => $conv['stratum'] ?? null,
                'turn_index' => $k,
                'turns_total' => count($turns),
                'message_index' => $turn['index'],
                'user_message' => $turn['content'],
                'archival_answer' => archivalAnswer($messages, $turn['index']),
                'history_messages' => count($historyForTurn),
                'response' => $result['response'] ?? null,
                'error' => $error,
                'tools' => $collector->tools,
                'provider_responses' => $collector->responses,
                'usage_calls' => $sink->calls,
                'tokens' => [
                    'input' => array_sum(array_column($sink->calls, 'input_tokens')),
                    'output' => array_sum(array_column($sink->calls, 'output_tokens')),
                    'cache_read' => array_sum(array_column($sink->calls, 'cache_read_tokens')),
                    'cache_write' => array_sum(array_column($sink->calls, 'cache_creation_tokens')),
                ],
                'requests_over_100k' => count(array_filter($sink->calls, static fn(array $c): bool => $c['over_100k'])),
                'cost_usd' => [
                    'input' => round($sumCost('input'), 6),
                    'output' => round($sumCost('output'), 6),
                    'cache_read' => round($sumCost('cache_read'), 6),
                    'cache_write' => round($sumCost('cache_write'), 6),
                    'total' => round($sumCost('total'), 6),
                ],
                'time_ms' => [
                    'total' => $totalMs,
                    'api' => array_sum(array_column($collector->responses, 'latency_ms')),
                    'tools' => (int) round(array_sum(array_column($collector->tools, 'elapsed_ms'))),
                ],
                'http_attempts' => $httpLog->attempts,
                'attempts' => count($httpLog->attempts),
                'retries' => max(0, count($httpLog->attempts) - count($collector->responses)),
                'blocked_tool_attempts' => $blockedLog,
                'db_alerts' => $alerter->events,
                'escalation' => null, // ChatService nie używa model_escalation (KROK 1b)
                'knowledge_gap' => $result['diagnostics']['knowledge_gap'] ?? null,
                'tool_loop_exhausted' => $collector->responses !== [] && end($collector->responses)['tool_calls'] !== [],
                'budget_spent_usd' => round($budget->spent(), 6),
                'finished_at' => date('c'),
            ]);
            $turnsRun++;
            usleep($sleepMs * 1000);

            if ($mode === 'continuous') {
                if ($error !== null || $store->saved === null) {
                    $broken = 'błąd poprzedniej tury w trybie continuous';
                } else {
                    $history = $store->saved['messages'];
                }
            }
        }
    }
    $budget->persist('finished');
} catch (EvalBudgetExceeded $e) {
    $write(['type' => 'abort', 'run_id' => $runId, 'reason' => $e->getMessage(), 'at' => date('c')]);
    $budget->persist('aborted_budget');
    fwrite(STDERR, '[eval_models] PRZERWANO: ' . $e->getMessage() . "\n");
    $exitCode = 3;
}

fclose($out);
fwrite(STDERR, sprintf("[eval_models] tur: %d, wydane: %.4f USD, prób HTTP: %d (nieudanych %d)\n", $turnsRun, $budget->spent(), $budget->attempts(), $budget->failedAttempts()));
exit($exitCode);
