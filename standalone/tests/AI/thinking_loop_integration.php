<?php

declare(strict_types=1);

/**
 * CHAT-T-197, KROK 3: test integracyjny poprawki bloków `thinking` na REALNYM API.
 *
 * KOSZTUJE (kilkadziesiąt centów) i wymaga: .env z ANTHROPIC_API_KEY i DATABASE_URL,
 * MySQL sklepu (na serwerze lokalnie, z laptopa przez tunel SSH: --mysql-port 13306).
 * NIE zapisuje do żadnej bazy: idzie ścieżką ewaluacyjną (scripts/eval_models.php).
 *
 * Pytania z syntetycznej próbki (bez danych klientów) wymagają dwóch KOLEJNYCH wywołań
 * narzędzi (wyszukanie produktu, potem jego warianty). Trzy biegi:
 *   1. claude-sonnet-5   normal          — poprawka na modelu produkcyjnym
 *   2. claude-sonnet-5-5 normal          — poprawka na kandydacie
 *   3. claude-sonnet-5-5 strip-thinking  — MUTANT: zachowanie sprzed poprawki
 * Oczekiwanie: 1 i 2 bez błędów API, z co najmniej jedną turą, w której iteracje 0 i 1
 * kończą się wywołaniem narzędzia. Mutant MA dać błąd API; jeśli nie daje, test wypisuje
 * to jawnie (zlecenie: „Jeśli nie daje, napisz to w raporcie").
 *
 * Uruchomienie (z standalone/):
 *   php tests/AI/thinking_loop_integration.php [--mysql-port 13306] [--out-dir ../_diag_local/eval_models] [--effort high]
 *
 * --effort high: przy effort z panelu (minimal→low) modele w pomiarze 2026-12-01 nie zwróciły
 * żadnego bloku thinking, więc mutant nie miał czego usunąć. `high` wymusza myślenie, żeby
 * sprawdzić sam mechanizm odsyłania bloków.
 */

$opts = getopt('', ['mysql-port:', 'out-dir:', 'max-usd:', 'effort:']);
$base = dirname(__DIR__, 2);
$outDir = $opts['out-dir'] ?? dirname($base) . '/_diag_local/eval_models';
$maxUsd = (string) ($opts['max-usd'] ?? '3');
$effortArg = isset($opts['effort']) ? ' --effort ' . escapeshellarg((string) $opts['effort']) : '';
$mysql = isset($opts['mysql-port']) ? ' --mysql-host 127.0.0.1 --mysql-port ' . escapeshellarg((string) $opts['mysql-port']) : '';

@mkdir($outDir, 0775, true);
$stamp = date('Ymd_His');
$samplePath = "{$outDir}/sample_krok3_{$stamp}.json";
file_put_contents($samplePath, json_encode([
    'kind' => 'krok3_synthetic',
    'conversations' => [
        ['conversation_id' => 900001, 'stratum' => 'synthetic', 'messages' => [
            ['role' => 'user', 'content' => 'Najpierw znajdź w sklepie komputer nurkowy Shearwater Peregrine TX, a potem sprawdź narzędziem wariantów, w jakich kolorach jest dostępny.'],
        ]],
        ['conversation_id' => 900002, 'stratum' => 'synthetic', 'messages' => [
            ['role' => 'user', 'content' => 'Znajdź maskę Scubapro Synergy 2 Trufit, a następnie sprawdź jej dostępne warianty kolorystyczne.'],
        ]],
    ],
], JSON_UNESCAPED_UNICODE));

$runs = [
    ['model' => 'claude-sonnet-5', 'variant' => 'normal'],
    ['model' => 'claude-sonnet-5-5', 'variant' => 'normal'],
    ['model' => 'claude-sonnet-5-5', 'variant' => 'strip-thinking'],
];

$results = [];
foreach ($runs as $run) {
    $out = "{$outDir}/krok3_{$stamp}_{$run['model']}_{$run['variant']}.jsonl";
    $cmd = sprintf(
        'cd %s && php scripts/eval_models.php --model %s --variant %s --sample %s --out %s --max-usd %s --run-label krok3%s%s 2>&1',
        escapeshellarg($base),
        escapeshellarg($run['model']),
        escapeshellarg($run['variant']),
        escapeshellarg($samplePath),
        escapeshellarg($out),
        escapeshellarg($maxUsd),
        $mysql,
        $effortArg,
    );
    $log = (string) shell_exec($cmd);
    echo "--- {$run['model']} {$run['variant']}\n" . trim($log) . "\n";

    $turns = [];
    foreach (file($out, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) ?: [] as $line) {
        $rec = json_decode($line, true);
        if (($rec['type'] ?? '') === 'turn') {
            $turns[] = $rec;
        }
    }
    $results[] = ['run' => $run, 'turns' => $turns, 'file' => basename($out)];
}

$passed = 0;
$failed = 0;
function check(string $name, bool $ok, string $detail = ''): void
{
    global $passed, $failed;
    $ok ? $passed++ : $failed++;
    echo ($ok ? '[OK] ' : '[FAIL] ') . $name . ($detail !== '' ? " — {$detail}" : '') . "\n";
}

/** Tura z dwoma kolejnymi iteracjami zakończonymi wywołaniem narzędzia (0 i 1). */
function chained(array $turn): bool
{
    $r = $turn['provider_responses'] ?? [];
    return count($r) >= 2 && $r[0]['tool_calls'] !== [] && $r[1]['tool_calls'] !== [];
}

function apiErrors(array $turn): array
{
    $errors = [];
    foreach ($turn['http_attempts'] ?? [] as $a) {
        if ($a['api_error'] !== null || $a['transport_error'] !== null || ($a['status'] ?? 0) >= 400) {
            $errors[] = ($a['status'] ?? '-') . ' ' . json_encode($a['api_error'] ?? $a['transport_error'], JSON_UNESCAPED_UNICODE);
        }
    }
    if (($turn['error'] ?? null) !== null) {
        $errors[] = $turn['error'];
    }
    return $errors;
}

echo "\n==== PODSUMOWANIE ====\n";
foreach ($results as $res) {
    $label = $res['run']['model'] . ' ' . $res['run']['variant'];
    foreach ($res['turns'] as $t) {
        $seq = array_map(static fn(array $r): string => sprintf('it%d[%s|thinking=%d|%s]', $r['iteration'], implode('+', $r['block_types']), $r['thinking_blocks'], $r['stop_reason'] ?? '-'), $t['provider_responses'] ?? []);
        echo "{$label} conv {$t['conversation_id']}: " . implode(' → ', $seq) . ' | narzędzia: ' . implode(',', array_column($t['tools'] ?? [], 'name')) . ' | błędy: ' . (apiErrors($t) === [] ? 'brak' : implode(' ; ', apiErrors($t))) . sprintf(' | koszt %.4f USD', $t['cost_usd']['total'] ?? 0) . "\n";
    }
}
echo "\n";

foreach ($results as $res) {
    $label = $res['run']['model'] . ' ' . $res['run']['variant'];
    $chainedTurns = array_values(array_filter($res['turns'], 'chained'));
    $errs = array_merge(...array_map('apiErrors', $res['turns'] ?: [[]]));
    $thinkingSeen = array_sum(array_map(static fn(array $t): int => array_sum(array_column($t['provider_responses'] ?? [], 'thinking_blocks')), $res['turns']));

    if ($res['run']['variant'] === 'normal') {
        check("{$label}: dwie kolejne iteracje z narzędziem w co najmniej jednej turze", $chainedTurns !== []);
        check("{$label}: zero błędów API", $errs === [], implode(' ; ', $errs));
        echo "     bloki thinking w odpowiedziach: {$thinkingSeen}\n";
    } else {
        $mutantVisible = $errs !== [];
        echo $mutantVisible
            ? "[OK] MUTANT {$label}: API zgłosiło błąd — " . implode(' ; ', $errs) . "\n"
            : "[UWAGA] MUTANT {$label}: API NIE zgłosiło błędu ani ostrzeżenia (tur z łańcuchem narzędzi: " . count($chainedTurns) . ", bloków thinking: {$thinkingSeen}). Zgłosić w raporcie.\n";
        $mutantVisible ? $passed++ : null;
    }
}

echo "\n==== WYNIK: {$passed} OK, {$failed} FAIL ====\n";
exit($failed === 0 ? 0 : 1);
