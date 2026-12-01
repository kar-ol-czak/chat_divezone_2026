<?php

declare(strict_types=1);

namespace DiveChat\Eval;

/**
 * Koszt żądania w ewaluacji (CHAT-T-197, KROK 4), z progiem długości promptu.
 *
 * Prompt żądania = input + odczyt cache + zapis cache (definicja Anthropic, sekcja
 * „Long context pricing"). Przekroczenie progu przenosi CAŁE żądanie na wyższe stawki.
 * Stawki: config/eval_model_prices.php. Model spoza pliku = wyjątek (głośno, bez zera).
 */
final class EvalPricing
{
    /** @param array<string, array{tiers: list<array{max_prompt_tokens: ?int, input: float, output: float, cache_read: float, cache_write: float}>}> $prices */
    public function __construct(private readonly array $prices) {}

    public static function fromConfig(string $path): self
    {
        $prices = require $path;
        if (!is_array($prices) || $prices === []) {
            throw new \RuntimeException("EvalPricing: pusty lub zły plik stawek {$path}");
        }

        return new self($prices);
    }

    public function has(string $modelId): bool
    {
        return isset($this->prices[$modelId]);
    }

    /**
     * @return array{input: float, output: float, cache_read: float, cache_write: float, max_prompt_tokens: ?int}
     */
    public function tierFor(string $modelId, int $promptTokens): array
    {
        $tiers = $this->prices[$modelId]['tiers']
            ?? throw new \RuntimeException("EvalPricing: brak stawek dla modelu {$modelId}");

        foreach ($tiers as $tier) {
            if ($tier['max_prompt_tokens'] === null || $promptTokens <= $tier['max_prompt_tokens']) {
                return $tier;
            }
        }

        throw new \RuntimeException("EvalPricing: brak progu dla {$modelId} przy {$promptTokens} tokenach");
    }

    /**
     * @return array{input: float, output: float, cache_read: float, cache_write: float, total: float, over_threshold: bool}
     */
    public function cost(string $modelId, int $input, int $output, int $cacheRead, int $cacheWrite): array
    {
        $prompt = $input + $cacheRead + $cacheWrite;
        $tier = $this->tierFor($modelId, $prompt);
        $baseTier = $this->prices[$modelId]['tiers'][0];

        $c = [
            'input' => $input / 1e6 * $tier['input'],
            'output' => $output / 1e6 * $tier['output'],
            'cache_read' => $cacheRead / 1e6 * $tier['cache_read'],
            'cache_write' => $cacheWrite / 1e6 * $tier['cache_write'],
        ];
        $c['total'] = $c['input'] + $c['output'] + $c['cache_read'] + $c['cache_write'];
        $c['over_threshold'] = $tier !== $baseTier;

        return $c;
    }

    /**
     * Górne oszacowanie kosztu żądania PRZED wysłaniem (rezerwacja budżetu, KROK 5):
     * cały prompt po najwyższej stawce wejściowej (input albo zapis cache) z progu, w który
     * wpada oszacowanie, plus pełne max_tokens po stawce wyjściowej.
     */
    public function reservation(string $modelId, int $estimatedPromptTokens, int $maxTokens): float
    {
        $tier = $this->tierFor($modelId, $estimatedPromptTokens);

        return $estimatedPromptTokens / 1e6 * max($tier['input'], $tier['cache_write'])
            + $maxTokens / 1e6 * $tier['output'];
    }
}
