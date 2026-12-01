<?php

declare(strict_types=1);

namespace DiveChat\AI;

use DiveChat\Config;
use GuzzleHttp\Client;
use GuzzleHttp\Exception\ClientException;
use GuzzleHttp\Exception\RequestException;
use GuzzleHttp\Exception\ServerException;

/**
 * Serwis generowania embeddingów (OpenAI text-embedding-3-large, 1536 dim).
 * Jeden reusowany klient HTTP.
 *
 * CHAT-T-200: każdy nieudany getEmbedding trafia do error_log ([EMBED-DOWN])
 * i do opcjonalnego $onFailure (produkcja: EmbeddingFailureAlert, wpięty
 * w public/index.php), po czym wyjątek leci dalej. Narzędzia łapią go
 * i przechodzą na tryb leksykalny.
 */
final class EmbeddingService
{
    private readonly Client $http;
    private readonly string $apiKey;

    /**
     * @param (\Closure(\Throwable): mixed)|null $onFailure wołany przy każdym błędzie, nie może przerwać rzutu
     * @param Client|null $http klient HTTP (testy: atrapa); null = klient OpenAI
     */
    public function __construct(
        private readonly ?\Closure $onFailure = null,
        ?Client $http = null,
    ) {
        $this->apiKey = Config::getRequired('OPENAI_API_KEY');
        $this->http = $http ?? new Client([
            'base_uri' => 'https://api.openai.com/',
            'timeout' => 15,
        ]);
    }

    /**
     * Generuje embedding dla tekstu.
     *
     * @param int $dimensions Wymiarowość wektora (1536 dla produktów, 3072 dla encyklopedii)
     * @return float[] Wektor o zadanej wymiarowości
     */
    public function getEmbedding(string $text, int $dimensions = 1536): array
    {
        try {
            $options = [
                'headers' => [
                    'Authorization' => "Bearer {$this->apiKey}",
                    'Content-Type' => 'application/json',
                ],
                'json' => [
                    'model' => 'text-embedding-3-large',
                    'input' => $text,
                    'dimensions' => $dimensions,
                ],
            ];

            $response = $this->requestWithRetry('POST', 'v1/embeddings', $options);

            $data = json_decode($response->getBody()->getContents(), true);
            $embedding = $data['data'][0]['embedding'] ?? null;
            if (!is_array($embedding) || $embedding === []) {
                throw new \UnexpectedValueException('OpenAI embeddings: brak wektora w odpowiedzi');
            }

            return $embedding;
        } catch (\Throwable $e) {
            $this->notifyFailure($e);
            throw $e;
        }
    }

    /**
     * Krótki opis błędu bez treści odpowiedzi i sekretów, np. "ClientException http=429".
     * Do search_debug, logu i tematu maila.
     */
    public static function describeFailure(\Throwable $e): string
    {
        $class = (new \ReflectionClass($e))->getShortName();
        $status = self::httpStatus($e);

        return $status !== null ? "{$class} http={$status}" : $class;
    }

    /** Kod HTTP odpowiedzi OpenAI, null gdy błąd nie niesie odpowiedzi (timeout, DNS, TypeError). */
    public static function httpStatus(\Throwable $e): ?int
    {
        if ($e instanceof RequestException && $e->getResponse() !== null) {
            return $e->getResponse()->getStatusCode();
        }

        return null;
    }

    private function notifyFailure(\Throwable $e): void
    {
        error_log('[EMBED-DOWN] ' . self::describeFailure($e));
        if ($this->onFailure === null) {
            return;
        }
        try {
            ($this->onFailure)($e);
        } catch (\Throwable $alertEx) {
            error_log('[EMBED-DOWN] callback alertu rzucil: ' . $alertEx->getMessage());
        }
    }

    /**
     * Retry: 1 ponowienie po 2s przy HTTP 429 lub 5xx.
     */
    private function requestWithRetry(string $method, string $uri, array $options): \Psr\Http\Message\ResponseInterface
    {
        try {
            return $this->http->request($method, $uri, $options);
        } catch (ServerException $e) {
            sleep(2);
            return $this->http->request($method, $uri, $options);
        } catch (ClientException $e) {
            if ($e->getResponse()->getStatusCode() === 429) {
                sleep(2);
                return $this->http->request($method, $uri, $options);
            }
            throw $e;
        }
    }
}
