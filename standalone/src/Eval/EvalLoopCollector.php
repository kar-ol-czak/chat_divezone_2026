<?php

declare(strict_types=1);

namespace DiveChat\Eval;

use DiveChat\AI\AIResponse;
use DiveChat\AI\ToolCall;
use DiveChat\Chat\ToolLoopObserver;

/**
 * Obserwator pętli narzędzi dla ewaluacji (CHAT-T-197): zapisuje każde wywołanie modelu
 * (typy bloków, liczba bloków thinking, stop_reason, opóźnienie) i każde wywołanie
 * narzędzia z argumentami i PEŁNYM wynikiem — wejście kontroli deterministycznych.
 */
final class EvalLoopCollector implements ToolLoopObserver
{
    /** @var list<array<string, mixed>> */
    public array $responses = [];

    /** @var list<array<string, mixed>> */
    public array $tools = [];

    public function onProviderResponse(int $iteration, AIResponse $response, int $latencyMs, string $modelId): void
    {
        $types = [];
        foreach ($response->providerContent as $block) {
            $type = is_object($block) ? ($block->type ?? '?') : (is_array($block) ? ($block['type'] ?? '?') : '?');
            $types[] = (string) $type;
        }

        $this->responses[] = [
            'iteration' => $iteration,
            'model' => $modelId,
            'latency_ms' => $latencyMs,
            'stop_reason' => $response->stopReason,
            'block_types' => $types,
            'thinking_blocks' => count(array_filter($types, static fn(string $t): bool => $t === 'thinking' || $t === 'redacted_thinking')),
            'tool_calls' => array_map(static fn(ToolCall $tc): string => $tc->name, $response->toolCalls),
            'text_chars' => mb_strlen((string) $response->content),
            'usage' => $response->usage,
        ];
    }

    public function onToolExecuted(int $iteration, ToolCall $toolCall, array $result, float $elapsedMs): void
    {
        $this->tools[] = [
            'iteration' => $iteration,
            'id' => $toolCall->id,
            'name' => $toolCall->name,
            'arguments' => $toolCall->arguments,
            'result' => $result,
            'elapsed_ms' => round($elapsedMs, 1),
            'error' => isset($result['error']) ? (string) $result['error'] : null,
        ];
    }
}
