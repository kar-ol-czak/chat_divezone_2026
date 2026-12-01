<?php

declare(strict_types=1);

/**
 * CHAT-T-200: search_products i get_expert_knowledge przy błędzie embeddingu.
 *
 * Atrapa OpenAI zwraca 429 insufficient_quota (jak 2026-12-01, rozmowa 1832).
 * Bazy: TYLKO ODCZYT (SELECT na Railway PG i MySQL PS). Alert NIE jest wpięty
 * (EmbeddingService dostaje licznik zamiast EmbeddingFailureAlert), więc nic nie pisze.
 * Uwaga: EmbeddingService przy 429 czeka 2 s i ponawia — test trwa ok. 20 s.
 *
 * Uruchomienie (z katalogu standalone/, MySQL PS przez tunel SSH na 13306):
 *   DB_HOST=127.0.0.1 DB_PORT=13306 php -d variables_order=EGPCS tests/Tools/EmbeddingFallbackTest.php
 * Mutant (kod bez łapania wyjątku, test MA wypaść FAIL):
 *   T200_MUTANT_PS=/tmp/ProductSearch_mutant.php ... albo T200_MUTANT_EK=/tmp/ExpertKnowledge_mutant.php
 */

require_once dirname(__DIR__) . '/bootstrap.php';

foreach (['T200_MUTANT_PS', 'T200_MUTANT_EK'] as $mutantVar) {
    $mutant = getenv($mutantVar);
    if (is_string($mutant) && $mutant !== '') {
        require_once $mutant; // przed pierwszym użyciem klasy: wersja z mutanta wygrywa z autoloadem
        echo "MUTANT: {$mutant}\n";
    }
}

use DiveChat\AI\EmbeddingService;
use DiveChat\Database\PostgresConnection;
use DiveChat\Editorial\EditorialPicksService;
use DiveChat\Shop\MysqlProductEnrichmentService;
use DiveChat\Tools\ExpertKnowledge;
use DiveChat\Tools\ProductSearch;
use DiveChat\Tools\SynonymExpander;
use GuzzleHttp\Client;
use GuzzleHttp\Handler\MockHandler;
use GuzzleHttp\HandlerStack;
use GuzzleHttp\Psr7\Response;

$envFile = dirname(__DIR__, 3) . '/.env';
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

/** Uruchamia przypadek; wyjątek z narzędzia = FAIL (tak wygląda błąd sprzed CHAT-T-200). */
function runCase(string $name, callable $fn): ?array
{
    try {
        return $fn();
    } catch (\Throwable $e) {
        check("{$name}: narzędzie nie rzuca", false, get_class($e) . ': ' . mb_substr($e->getMessage(), 0, 120));
        return null;
    }
}

$failures = 0;
$quota429 = static fn() => new Response(429, ['Content-Type' => 'application/json'],
    '{"error":{"message":"You exceeded your current quota","type":"insufficient_quota","code":"insufficient_quota"}}');
$handler = new MockHandler();
$handler->append(...array_fill(0, 64, $quota429())); // zapas na ponowienia
$embedding = new EmbeddingService(
    static function (\Throwable $e) use (&$failures): void { $failures++; },
    new Client(['handler' => HandlerStack::create($handler), 'base_uri' => 'https://api.openai.com/']),
);

$pg = PostgresConnection::getInstance();
$productSearch = new ProductSearch($embedding, $pg, new SynonymExpander($pg), new MysqlProductEnrichmentService(), new EditorialPicksService($pg));
$expert = new ExpertKnowledge($embedding, $pg);

// --- search_products ---
echo "\n=== 1. search_products: argumenty z rozmowy 1832 (VDS Smart, navigational) ===\n";
$failures = 0;
$r = runCase('1832', static fn() => $productSearch->execute([
    'query' => 'VDS Smart',
    'filters' => ['in_stock_only' => false],
    'search_plan' => ['intent' => 'navigational', 'reasoning' => 'test T-200', 'exact_keywords' => ['VDS', 'Smart']],
]));
if ($r !== null) {
    $ids = array_column($r['products'] ?? [], 'id');
    check('wynik niepusty', count($ids) > 0, 'count=' . count($ids));
    check('zawiera 4599 System VDS Smart', in_array(4599, $ids, true), implode(',', $ids));
    check('search_debug.embedding_failed = true', ($r['search_debug']['embedding_failed'] ?? null) === true);
    check('embedding_error = ClientException http=429', ($r['search_debug']['embedding_error'] ?? null) === 'ClientException http=429',
        (string) ($r['search_debug']['embedding_error'] ?? 'brak'));
    $tracks = $r['search_debug']['tracks'] ?? [];
    check('tory semantyczne puste', ($tracks['name_count'] ?? -1) === 0 && ($tracks['desc_count'] ?? -1) === 0 && ($tracks['jargon_count'] ?? -1) === 0,
        json_encode($tracks));
    check('FTS albo trigram coś zwrócił', ($tracks['fts_count'] ?? 0) + ($tracks['trigram_count'] ?? 0) > 0, json_encode($tracks));
    check('notice dla modelu', is_string($r['notice'] ?? null) && ($r['search_mode'] ?? null) === 'lexical_fallback');
    check('callback awarii wołany 1x na wywołanie', $failures === 1, "failures={$failures}");
}

echo "\n=== 2. search_products: 'czarny VDS smart' (przykład ze zlecenia, bez exact_keywords) ===\n";
$r = runCase('czarny VDS', static fn() => $productSearch->execute([
    'query' => 'czarny VDS smart',
    'search_plan' => ['intent' => 'exploratory', 'reasoning' => 'test T-200'],
    'filters' => ['in_stock_only' => false],
]));
if ($r !== null) {
    $ids = array_column($r['products'] ?? [], 'id');
    check('wynik niepusty', count($ids) > 0, 'count=' . count($ids));
    check('zawiera 4599', in_array(4599, $ids, true), implode(',', $ids));
}

echo "\n=== 3. search_products: fallback kategorii T-017 w trybie bez wektora ===\n";
$r = runCase('T-017', static fn() => $productSearch->execute([
    'query' => 'VDS Smart',
    'category' => 'Płetwy',
    'filters' => ['in_stock_only' => false],
    'search_plan' => ['intent' => 'navigational', 'reasoning' => 'test T-200', 'exact_keywords' => ['VDS', 'Smart']],
]));
if ($r !== null) {
    $ids = array_column($r['products'] ?? [], 'id');
    check('category_fallback = true', ($r['search_debug']['category_fallback'] ?? false) === true);
    check('po fallbacku zawiera 4599', in_array(4599, $ids, true), implode(',', $ids));
    check('flaga awarii zachowana po fallbacku', ($r['search_debug']['embedding_failed'] ?? null) === true);
}

echo "\n=== 4. search_products: zapytanie bez trafień ===\n";
$r = runCase('pusty', static fn() => $productSearch->execute([
    'query' => 'qqzzxxv',
    'search_plan' => ['intent' => 'exploratory', 'reasoning' => 'test T-200'],
]));
if ($r !== null) {
    check('0 produktów', ($r['products'] ?? null) === []);
    check('komunikat: brak wyniku NIE oznacza braku produktu', str_contains($r['message'] ?? '', 'NIE oznacza'), (string) ($r['message'] ?? ''));
    check('search_mode = lexical_fallback', ($r['search_mode'] ?? null) === 'lexical_fallback');
}

// --- get_expert_knowledge ---
echo "\n=== 5. get_expert_knowledge: 'jaki automat oddechowy wybrać' ===\n";
$failures = 0;
$r = runCase('EK', static fn() => $expert->execute(['query' => 'jaki automat oddechowy wybrać']));
if ($r !== null) {
    $keys = array_column($r['knowledge'] ?? [], 'concept_key');
    check('wynik niepusty', count($keys) > 0, 'count=' . count($keys));
    check('pierwszy = AUTOMAT_ODDECHOWY', ($keys[0] ?? null) === 'AUTOMAT_ODDECHOWY', implode(',', $keys));
    check('brak pola similarity (to nie cosine)', !array_key_exists('similarity', $r['knowledge'][0] ?? ['similarity' => 1]));
    check('search_mode + notice', ($r['search_mode'] ?? null) === 'lexical_fallback' && is_string($r['notice'] ?? null));
    check('search_debug.embedding_failed', ($r['search_debug']['embedding_failed'] ?? null) === true);
    check('domyślne chunk_types (definition/faq/purchase)', array_diff(array_column($r['knowledge'], 'chunk_type'), ['definition', 'faq', 'purchase']) === []);
    check('callback awarii wołany 1x', $failures === 1, "failures={$failures}");
}

echo "\n=== 6. get_expert_knowledge: filtr concept_key ===\n";
// Słowo "nurkowa" trafia też w LOGBOOK, BUTLA_NURKOWA itd. — filtr musi je odciąć.
// (Pierwsza wersja testu pytała "jak wybrać": żaden chunk LATARKA_NURKOWA nie ma "wybra",
// wynik był poprawnie pusty, więc zapytanie testowe było źle dobrane.)
$r = runCase('EK concept', static fn() => $expert->execute([
    'query' => 'latarka nurkowa', 'concept_key' => 'LATARKA_NURKOWA', 'chunk_types' => ['faq', 'purchase'],
]));
if ($r !== null) {
    $keys = array_values(array_unique(array_column($r['knowledge'] ?? [], 'concept_key')));
    check('tylko LATARKA_NURKOWA', $keys === ['LATARKA_NURKOWA'], implode(',', $keys));
    check('tylko faq/purchase', array_diff(array_column($r['knowledge'], 'chunk_type'), ['faq', 'purchase']) === []);
}

echo "\n=== 7. get_expert_knowledge: bez trafień i puste zapytanie ===\n";
foreach (['qqzzxxv', 'co?'] as $q) {
    $r = runCase("EK '{$q}'", static fn() => $expert->execute(['query' => $q]));
    if ($r !== null) {
        check("'{$q}': unavailable = true", ($r['unavailable'] ?? null) === true);
        check("'{$q}': komunikat NIE udaje braku wiedzy", str_contains($r['message'] ?? '', 'NIE znaczy'), (string) ($r['message'] ?? ''));
    }
}

echo "\n=== 8. buildLexicalTsQuery (bez bazy) ===\n";
$cases = [
    'jaki automat oddechowy wybrać' => 'autom:* | oddec:* | wybra:*',
    "x'; DROP TABLE encyclopedia_chunks; --" => 'drop:* | table:* | encyc:* | chunk:*',
    'Suunto D5 2000' => 'suunt:* | 2000:*',
    'płetwy dla dzieci' => 'płetw:* | dziec:*',
    '' => '',
];
foreach ($cases as $in => $expected) {
    $got = ExpertKnowledge::buildLexicalTsQuery($in);
    check("'{$in}' → '{$expected}'", $got === $expected, "got='{$got}'");
}

echo "\n=== 9. EmbeddingService: callback rzuca, a i tak leci oryginalny wyjątek ===\n";
$h2 = new MockHandler([$quota429(), $quota429()]);
$svc = new EmbeddingService(
    static function (\Throwable $e): void { throw new \LogicException('callback padł'); },
    new Client(['handler' => HandlerStack::create($h2), 'base_uri' => 'https://api.openai.com/']),
);
try {
    $svc->getEmbedding('test');
    check('rzuca', false, 'brak wyjątku');
} catch (\Throwable $e) {
    check('oryginalny ClientException, nie wyjątek callbacku', $e instanceof \GuzzleHttp\Exception\ClientException, get_class($e));
}

echo "\n=== 10. EmbeddingService: odpowiedź 200 bez wektora = jawny błąd ===\n";
$h3 = new MockHandler([new Response(200, [], '{"data":[]}')]);
$count = 0;
$svc = new EmbeddingService(
    static function (\Throwable $e) use (&$count): void { $count++; },
    new Client(['handler' => HandlerStack::create($h3), 'base_uri' => 'https://api.openai.com/']),
);
try {
    $svc->getEmbedding('test');
    check('rzuca', false, 'brak wyjątku');
} catch (\Throwable $e) {
    check('UnexpectedValueException + callback 1x', $e instanceof \UnexpectedValueException && $count === 1, get_class($e) . " count={$count}");
}

echo "\n=== WYNIK: {$passed} OK, {$failed} FAIL ===\n";
exit($failed === 0 ? 0 : 1);
