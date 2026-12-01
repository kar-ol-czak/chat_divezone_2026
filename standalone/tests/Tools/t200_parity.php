<?php

declare(strict_types=1);

/**
 * CHAT-T-200 KROK 3 — kontrola dodatnia: przy SPRAWNYM embeddingu kolejność wyników
 * search_products ma być identyczna przed zmianą i po zmianie.
 *
 * Wektory zapytań są ZAMROŻONE (jeden odczyt z OpenAI, plik JSON), żeby porównanie
 * mierzyło wyłącznie kod, a nie drobny szum embeddingów między wywołaniami.
 * Bazy: TYLKO ODCZYT (ProductSearch robi SELECT na Railway PG i MySQL PS).
 *
 * Uruchomienie (lokalnie, z katalogu standalone/):
 *   php tests/Tools/t200_parity.php fetch <queries.json> <vectors.json>   # 1x OpenAI
 *   php tests/Tools/t200_parity.php run   <queries.json> <vectors.json> <out.json>
 *   php tests/Tools/t200_parity.php diff  <before.json> <after.json>
 *
 * Tryb run działa na kodzie sprzed i po CHAT-T-200: EmbeddingService jest składany
 * bez konstruktora (refleksja), klient HTTP podmieniony na atrapę z zamrożonymi wektorami.
 */

require_once dirname(__DIR__) . '/bootstrap.php';

use DiveChat\AI\EmbeddingService;
use DiveChat\Database\PostgresConnection;
use DiveChat\Editorial\EditorialPicksService;
use DiveChat\Shop\MysqlProductEnrichmentService;
use DiveChat\Tools\ProductSearch;
use DiveChat\Tools\SynonymExpander;
use GuzzleHttp\Client;
use GuzzleHttp\Promise\Create;
use GuzzleHttp\Psr7\Response;
use Psr\Http\Message\RequestInterface;

function t200LoadEnv(): void
{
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
}

/** EmbeddingService z atrapą HTTP — działa na klasie przed i po zmianie (bez konstruktora). */
function t200FrozenEmbeddingService(array $vectors): EmbeddingService
{
    $handler = static function (RequestInterface $request, array $options) use ($vectors) {
        $body = json_decode((string) $request->getBody(), true);
        $input = $body['input'] ?? '';
        if (!isset($vectors[$input])) {
            throw new RuntimeException("Brak zamrożonego wektora dla: {$input}");
        }
        return Create::promiseFor(new Response(200, [], json_encode(['data' => [['embedding' => $vectors[$input]]]])));
    };
    $client = new Client(['handler' => $handler, 'base_uri' => 'https://api.openai.com/']);

    $ref = new ReflectionClass(EmbeddingService::class);
    $svc = $ref->newInstanceWithoutConstructor();
    $props = array_map(static fn(ReflectionProperty $p) => $p->getName(), $ref->getProperties());
    Closure::bind(static function (EmbeddingService $s) use ($client, $props): void {
        foreach ($props as $name) {
            $s->{$name} = match ($name) {
                'http' => $client,
                'apiKey' => 'frozen',
                default => null,
            };
        }
    }, null, EmbeddingService::class)($svc);

    return $svc;
}

$mode = $argv[1] ?? '';
t200LoadEnv();

if ($mode === 'fetch') {
    $queries = json_decode(file_get_contents($argv[2]), true);
    $http = new Client(['base_uri' => 'https://api.openai.com/', 'timeout' => 30]);
    $vectors = [];
    foreach ($queries as $q) {
        $text = $q['args']['query'];
        $resp = $http->post('v1/embeddings', [
            'headers' => ['Authorization' => 'Bearer ' . $_ENV['OPENAI_API_KEY']],
            'json' => ['model' => 'text-embedding-3-large', 'input' => $text, 'dimensions' => 1536],
        ]);
        $vectors[$text] = json_decode((string) $resp->getBody(), true)['data'][0]['embedding'];
        echo "wektor: {$text}\n";
    }
    file_put_contents($argv[3], json_encode($vectors));
    exit(0);
}

if ($mode === 'run') {
    $queries = json_decode(file_get_contents($argv[2]), true);
    $vectors = json_decode(file_get_contents($argv[3]), true);
    $pg = PostgresConnection::getInstance();
    $tool = new ProductSearch(
        t200FrozenEmbeddingService($vectors),
        $pg,
        new SynonymExpander($pg),
        new MysqlProductEnrichmentService(),
        new EditorialPicksService($pg),
    );
    $out = [];
    foreach ($queries as $q) {
        $r = $tool->execute($q['args']);
        $out[] = [
            'query' => $q['args']['query'],
            'products' => array_map(static fn(array $p) => [
                'id' => $p['id'], 'name' => $p['name'], 'similarity' => $p['similarity'] ?? null,
            ], $r['products'] ?? []),
            'message' => $r['message'] ?? null,
            'tracks' => $r['search_debug']['tracks'] ?? null,
            'category_fallback' => $r['search_debug']['category_fallback'] ?? false,
            'embedding_failed' => $r['search_debug']['embedding_failed'] ?? null,
        ];
        echo $q['args']['query'] . ' → ' . implode(',', array_column($out[count($out) - 1]['products'], 'id')) . "\n";
    }
    file_put_contents($argv[4], json_encode($out, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT));
    exit(0);
}

if ($mode === 'diff') {
    $before = json_decode(file_get_contents($argv[2]), true);
    $after = json_decode(file_get_contents($argv[3]), true);
    $same = 0;
    foreach ($before as $i => $b) {
        $a = $after[$i] ?? null;
        $ok = $a !== null
            && $a['query'] === $b['query']
            && $a['products'] === $b['products']
            && $a['tracks'] === $b['tracks']
            && $a['category_fallback'] === $b['category_fallback']
            && $a['embedding_failed'] === null;
        echo ($ok ? '[IDENTYCZNE] ' : '[RÓŻNICA] ') . $b['query'] . ' (' . count($b['products']) . " wyników)\n";
        $same += $ok ? 1 : 0;
    }
    echo "IDENTYCZNE: {$same}/" . count($before) . "\n";
    exit($same === count($before) ? 0 : 1);
}

fwrite(STDERR, "Uzycie: fetch|run|diff (patrz naglowek pliku)\n");
exit(2);
