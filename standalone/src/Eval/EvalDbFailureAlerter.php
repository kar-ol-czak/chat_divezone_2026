<?php

declare(strict_types=1);

namespace DiveChat\Eval;

use DiveChat\Usage\DbFailureAlerterInterface;

/**
 * Alert awarii bazy w ewaluacji (CHAT-T-197): bez zapisu i bez maila, tylko notatka
 * do rekordu tury. Błąd narzędzia i tak trafia do tool_result (jak w produkcji).
 */
final class EvalDbFailureAlerter implements DbFailureAlerterInterface
{
    /** @var list<array{tool: string, error: string}> */
    public array $events = [];

    public function maybeAlert(\Throwable $e, string $toolName): void
    {
        $this->events[] = ['tool' => $toolName, 'error' => substr($e->getMessage(), 0, 500)];
    }
}
