<?php

declare(strict_types=1);

namespace DiveChat\Tools;

use DiveChat\AI\EmbeddingService;
use DiveChat\Database\PostgresConnection;

/**
 * Wyszukiwanie semantyczne w encyklopedii sprzętu nurkowego.
 * Dane z encyclopedia_chunks (PostgreSQL/pgvector, 525 chunków, 105 haseł).
 *
 * CHAT-T-200: przy błędzie embeddingu tryb awaryjny — FTS liczony w locie
 * (to_tsvector na nazwie hasła i treści, bez kolumny i indeksu, 530 wierszy,
 * pomiar ~100 ms). Wynik NIE ma pola similarity (to nie cosine), ma flagę
 * search_mode=lexical_fallback. Pusty wynik w tym trybie = "chwilowo niedostępne",
 * nigdy "brak wiedzy".
 */
final class ExpertKnowledge implements ToolInterface
{
    private const EMBEDDING_DIM = 3072;

    /** CHAT-T-200: tokeny dłuższe niż tyle znaków skracane do prefiksu (odmiana PL: automat/automatu). */
    private const LEXICAL_PREFIX_LEN = 5;
    private const LEXICAL_MAX_TOKENS = 8;
    private const LEXICAL_STOPWORDS = [
        'jaki', 'jaka', 'jakie', 'jakiego', 'jakiej', 'czy', 'dla', 'oraz', 'jest', 'się', 'sie',
        'który', 'która', 'które', 'mam', 'masz', 'chcę', 'chce', 'jak', 'co', 'czym', 'czego',
        'the', 'and', 'for', 'with', 'what', 'which', 'how',
    ];

    public function __construct(
        private readonly EmbeddingService $embeddingService,
        private readonly PostgresConnection $db,
    ) {}

    public function getName(): string
    {
        return 'get_expert_knowledge';
    }

    public function getDescription(): string
    {
        return 'Przeszukuje encyklopedię sprzętu nurkowego (105 haseł). '
             . 'Zawiera definicje, podtypy, parametry zakupowe, FAQ klientów, cross-sell i porady sprzedawcy. '
             . 'UŻYWAJ PRZED search_products gdy klient pyta o porady, porównania lub "jaki sprzęt wybrać". '
             . 'Wynik daje kontekst ekspercki który pomaga lepiej dobrać produkty.';
    }

    public function getParametersSchema(): array
    {
        return [
            'type' => 'object',
            'properties' => [
                'query' => [
                    'type' => 'string',
                    'description' => 'Pytanie lub temat do wyszukania w encyklopedii sprzętu nurkowego',
                ],
                'chunk_types' => [
                    'type' => 'array',
                    'items' => [
                        'type' => 'string',
                        'enum' => ['definition', 'synonyms', 'purchase', 'faq', 'seller'],
                    ],
                    'description' => 'Typy chunków do przeszukania. '
                        . 'definition: co to jest, jak działa. '
                        . 'synonyms: nazwy, slang, frazy wyszukiwania. '
                        . 'purchase: parametry zakupowe, cross-sell, porównania. '
                        . 'faq: odpowiedzi na typowe pytania klientów. '
                        . 'seller: wewnętrzne porady sprzedawcy (nie cytuj klientowi). '
                        . 'Domyślnie: ["definition", "faq", "purchase"].',
                ],
                'concept_key' => [
                    'type' => 'string',
                    'description' => 'Opcjonalny filtr na konkretne hasło, np. "AUTOMAT_ODDECHOWY". '
                        . 'Użyj gdy wiesz dokładnie jakiego sprzętu dotyczy pytanie.',
                ],
            ],
            'required' => ['query'],
        ];
    }

    public function execute(array $params): array
    {
        $query = $params['query'] ?? '';
        $chunkTypes = $params['chunk_types'] ?? ['definition', 'faq', 'purchase'];
        $conceptKey = $params['concept_key'] ?? null;

        // CHAT-T-200: błąd embeddingu → tryb leksykalny zamiast błędu narzędzia.
        try {
            $embedding = $this->embeddingService->getEmbedding($query, self::EMBEDDING_DIM);
        } catch (\Throwable $e) {
            $reason = EmbeddingService::describeFailure($e);
            error_log("[EMBED-FALLBACK] tool=get_expert_knowledge mode=lexical reason={$reason}");
            return $this->searchLexical($query, $chunkTypes, $conceptKey, $reason);
        }
        $vectorStr = '[' . implode(',', $embedding) . ']';

        // Budowanie warunków WHERE i parametrów
        $conditions = [];
        $sqlParams = [];

        // Filtr chunk_type
        if (!empty($chunkTypes)) {
            $placeholders = implode(',', array_fill(0, count($chunkTypes), '?'));
            $conditions[] = "chunk_type IN ({$placeholders})";
            $sqlParams = array_merge($sqlParams, $chunkTypes);
        }

        // Filtr concept_key
        if ($conceptKey !== null) {
            $conditions[] = 'concept_key = ?';
            $sqlParams[] = $conceptKey;
        }

        // Similarity threshold
        $conditions[] = '1 - (embedding <=> ?::vector) > 0.45';
        $sqlParams[] = $vectorStr;

        $where = !empty($conditions) ? 'WHERE ' . implode(' AND ', $conditions) : '';

        // Parametry: SELECT vector, filtry w WHERE (chunk_types + concept_key + threshold vector), ORDER BY vector
        $sql = "SELECT concept_key, chunk_type, content, name_pl,
                       1 - (embedding <=> ?::vector) AS similarity,
                       metadata
                FROM encyclopedia_chunks
                {$where}
                ORDER BY embedding <=> ?::vector
                LIMIT 5";

        // SELECT vector + WHERE params + ORDER BY vector
        $finalParams = [$vectorStr, ...$sqlParams, $vectorStr];

        $results = $this->db->fetchAll($sql, $finalParams);

        if (empty($results)) {
            return [
                'knowledge' => [],
                'message' => 'Nie znaleziono wiedzy na ten temat w encyklopedii.',
            ];
        }

        return [
            'knowledge' => array_map(fn(array $row) => [
                'concept_key' => $row['concept_key'],
                'name' => $row['name_pl'],
                'chunk_type' => $row['chunk_type'],
                'content' => $row['content'],
                'similarity' => round((float) $row['similarity'], 3),
            ], $results),
            'count' => count($results),
        ];
    }

    /**
     * CHAT-T-200: tryb awaryjny bez embeddingu. Te same filtry chunk_types / concept_key,
     * ranking ts_rank z wagą A dla nazwy hasła i D dla treści.
     *
     * @param list<string> $chunkTypes
     */
    private function searchLexical(string $query, array $chunkTypes, ?string $conceptKey, string $reason): array
    {
        $tsQuery = self::buildLexicalTsQuery($query);
        $debug = [
            'embedding_failed' => true,
            'embedding_error' => $reason,
            'search_mode' => 'lexical_fallback',
            'tsquery' => $tsQuery,
        ];

        $rows = [];
        if ($tsQuery !== '') {
            $conditions = [];
            $sqlParams = [];
            if (!empty($chunkTypes)) {
                $conditions[] = 'chunk_type IN (' . implode(',', array_fill(0, count($chunkTypes), '?')) . ')';
                $sqlParams = array_merge($sqlParams, $chunkTypes);
            }
            if ($conceptKey !== null) {
                $conditions[] = 'concept_key = ?';
                $sqlParams[] = $conceptKey;
            }
            $where = !empty($conditions) ? 'WHERE ' . implode(' AND ', $conditions) : '';

            $rows = $this->db->fetchAll(
                "SELECT c.concept_key, c.chunk_type, c.content, c.name_pl, ts_rank(c.doc, q) AS lexical_rank
                 FROM (
                     SELECT concept_key, chunk_type, content, name_pl,
                            setweight(to_tsvector('diving_simple', coalesce(name_pl, '')), 'A')
                            || setweight(to_tsvector('diving_simple', content), 'D') AS doc
                     FROM encyclopedia_chunks
                     {$where}
                 ) c, to_tsquery('diving_simple', ?) q
                 WHERE c.doc @@ q
                 ORDER BY lexical_rank DESC
                 LIMIT 5",
                [...$sqlParams, $tsQuery],
            );
        }

        if (empty($rows)) {
            return [
                'knowledge' => [],
                'unavailable' => true,
                'search_mode' => 'lexical_fallback',
                'message' => 'Wyszukiwanie w encyklopedii jest chwilowo niedostępne (awaria wyszukiwania '
                    . 'semantycznego), a dopasowanie słów kluczowych nic nie zwróciło. To NIE znaczy, '
                    . 'że encyklopedia nie ma wiedzy na ten temat.',
                'search_debug' => $debug,
            ];
        }

        $debug['lexical_ranks'] = array_map(static fn(array $r) => round((float) $r['lexical_rank'], 3), $rows);

        return [
            'knowledge' => array_map(static fn(array $row) => [
                'concept_key' => $row['concept_key'],
                'name' => $row['name_pl'],
                'chunk_type' => $row['chunk_type'],
                'content' => $row['content'],
            ], $rows),
            'count' => count($rows),
            'search_mode' => 'lexical_fallback',
            'notice' => 'Wyszukiwanie semantyczne w encyklopedii jest chwilowo niedostępne. Wyniki '
                . 'z dopasowania słów kluczowych, mogą być mniej trafne niż zwykle.',
            'search_debug' => $debug,
        ];
    }

    /**
     * CHAT-T-200: zapytanie → tsquery "tok:* | tok:*". Tokeny wyłącznie z liter i cyfr
     * (składnia tsquery nie do wstrzyknięcia), bez stopwordów i tokenów < 3 znaków,
     * dłuższe skrócone do prefiksu. Pusty string = nie ma czego szukać.
     * Public static — testowalna bez bazy.
     */
    public static function buildLexicalTsQuery(string $query): string
    {
        $tokens = preg_split('/[^\p{L}\p{N}]+/u', mb_strtolower($query), -1, PREG_SPLIT_NO_EMPTY);
        if ($tokens === false) {
            return '';
        }

        $prefixes = [];
        foreach ($tokens as $token) {
            if (mb_strlen($token) < 3 || in_array($token, self::LEXICAL_STOPWORDS, true)) {
                continue;
            }
            $prefixes[mb_substr($token, 0, self::LEXICAL_PREFIX_LEN)] = true;
            if (count($prefixes) >= self::LEXICAL_MAX_TOKENS) {
                break;
            }
        }

        // int|string: klucz "2000" PHP zamienia na int (pułapka z T-020).
        return implode(' | ', array_map(static fn(int|string $p) => "{$p}:*", array_keys($prefixes)));
    }
}
