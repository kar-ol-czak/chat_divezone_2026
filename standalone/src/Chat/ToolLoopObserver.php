<?php

declare(strict_types=1);

namespace DiveChat\Chat;

use DiveChat\AI\AIResponse;
use DiveChat\AI\ToolCall;

/**
 * Obserwator pętli narzędzi ChatService (CHAT-T-197, ADR-142 nota 1).
 *
 * Wynik handle() nie niesie argumentów ani pełnych wyników narzędzi, a ewaluacja
 * modeli ich potrzebuje (kontrole cen i produktów względem wyniku z TEGO SAMEGO
 * przebiegu). Produkcja nie przekazuje obserwatora — ChatService nic wtedy nie woła.
 *
 * Obserwator NIE może zmieniać przebiegu: dostaje kopie wartości, a wyjątek z niego
 * przerywa turę (ewaluacja chce głośnej awarii, nie cichej).
 */
interface ToolLoopObserver
{
    /** Po każdej odpowiedzi providera (iteracja od 0). */
    public function onProviderResponse(int $iteration, AIResponse $response, int $latencyMs, string $modelId): void;

    /** Po wykonaniu narzędzia, z pełnym wynikiem (także search_debug). */
    public function onToolExecuted(int $iteration, ToolCall $toolCall, array $result, float $elapsedMs): void;
}
