<?php

declare(strict_types=1);

namespace DiveChat\Eval;

use DiveChat\AI\AIProviderFactoryInterface;
use DiveChat\AI\AIProviderInterface;
use DiveChat\AI\ClaudeProvider;
use DiveChat\Enum\AIModel;
use GuzzleHttp\Client;
use GuzzleHttp\Exception\RequestException;
use GuzzleHttp\HandlerStack;
use GuzzleHttp\Promise\Create;
use Psr\Http\Message\RequestInterface;
use Psr\Http\Message\ResponseInterface;

/**
 * Fabryka providerów ewaluacji (CHAT-T-197).
 *
 * Tworzy PRODUKCYJNY ClaudeProvider (ten sam kod budowy żądania i pętli), tylko z klientem
 * HTTP, który przed każdą próbą (także ponowieniem z requestWithRetry) rezerwuje budżet,
 * a po odpowiedzi rozlicza koszt z `usage` i zapisuje próbę w EvalHttpLog.
 * Zakres ADR-142 nota 1: tylko modele Claude. Inny provider = wyjątek.
 */
final class EvalProviderFactory implements AIProviderFactoryInterface
{
    /** Szacunek tokenów promptu z rozmiaru ciała żądania: bajty / 2 (celowo zawyżony). */
    private const BYTES_PER_TOKEN_ESTIMATE = 2.0;

    private ?AIProviderInterface $provider = null;

    public function __construct(
        private readonly EvalBudget $budget,
        private readonly EvalPricing $pricing,
        private readonly EvalHttpLog $log,
        private readonly bool $stripThinking = false,
    ) {}

    public function createForModel(?string $modelId): AIProviderInterface
    {
        $model = $modelId !== null ? AIModel::tryFrom($modelId) : null;
        if ($model === null || $model->provider() !== 'claude') {
            throw new \RuntimeException("EvalProviderFactory: obsługiwane tylko modele Claude z enuma, podano: " . var_export($modelId, true));
        }

        if ($this->provider === null) {
            $claude = new ClaudeProvider($this->buildClient());
            $this->provider = $this->stripThinking ? new EvalStripThinkingProvider($claude) : $claude;
        }

        return $this->provider;
    }

    private function buildClient(): Client
    {
        $stack = HandlerStack::create();
        $stack->push(function (callable $handler): callable {
            return function (RequestInterface $request, array $options) use ($handler) {
                $body = (string) $request->getBody();
                $request->getBody()->rewind();
                $payload = json_decode($body, true) ?: [];
                $model = (string) ($payload['model'] ?? '');
                $maxTokens = (int) ($payload['max_tokens'] ?? 0);
                $estPrompt = (int) ceil(strlen($body) / self::BYTES_PER_TOKEN_ESTIMATE);
                $estimate = $this->pricing->reservation($model, $estPrompt, $maxTokens);

                $id = $this->budget->reserve($estimate); // EvalBudgetExceeded = żądanie nie wychodzi
                $t0 = microtime(true);

                return $handler($request, $options)->then(
                    function (ResponseInterface $response) use ($id, $t0, $model, $estimate, $estPrompt): ResponseInterface {
                        $raw = (string) $response->getBody();
                        $response->getBody()->rewind();
                        $this->settle($id, $t0, $model, $estimate, $estPrompt, $response->getStatusCode(), $raw, null);

                        return $response;
                    },
                    function ($reason) use ($id, $t0, $model, $estimate, $estPrompt) {
                        $status = null;
                        $raw = '';
                        if ($reason instanceof RequestException && $reason->getResponse() !== null) {
                            $status = $reason->getResponse()->getStatusCode();
                            $raw = (string) $reason->getResponse()->getBody();
                            $reason->getResponse()->getBody()->rewind();
                        }
                        $message = $reason instanceof \Throwable ? $reason->getMessage() : (string) $reason;
                        $this->settle($id, $t0, $model, $estimate, $estPrompt, $status, $raw, $message);

                        return Create::rejectionFor($reason);
                    },
                );
            };
        });

        // base_uri i timeout jak w produkcyjnym ClaudeProvider::__construct.
        return new Client([
            'base_uri' => 'https://api.anthropic.com/',
            'timeout' => 30,
            'handler' => $stack,
        ]);
    }

    private function settle(int $id, float $t0, string $model, float $estimate, int $estPrompt, ?int $status, string $raw, ?string $transportError): void
    {
        $ms = (int) round((microtime(true) - $t0) * 1000);
        $ok = $status !== null && $status < 400 && $transportError === null;
        $actual = 0.0;
        $usage = null;
        $apiError = null;

        $data = $raw !== '' ? json_decode($raw, true) : null;
        if ($ok && is_array($data) && isset($data['usage'])) {
            $usage = $data['usage'];
            $cost = $this->pricing->cost(
                $model,
                (int) ($usage['input_tokens'] ?? 0),
                (int) ($usage['output_tokens'] ?? 0),
                (int) ($usage['cache_read_input_tokens'] ?? 0),
                (int) ($usage['cache_creation_input_tokens'] ?? 0),
            );
            $actual = $cost['total'];
        } elseif (is_array($data) && isset($data['error'])) {
            $apiError = $data['error'];
        }

        $this->budget->settle($id, $actual, !$ok);
        $this->log->add([
            'status' => $status,
            'ms' => $ms,
            'reserved_usd' => round($estimate, 6),
            'estimated_prompt_tokens' => $estPrompt,
            'actual_usd' => round($actual, 6),
            'api_error' => $apiError,
            'transport_error' => $transportError !== null ? substr($transportError, 0, 500) : null,
        ]);
    }
}
