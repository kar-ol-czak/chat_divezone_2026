<?php

declare(strict_types=1);

namespace DiveChat\Eval;

use DiveChat\Tools\ToolInterface;

/**
 * Atrapa narzędzia ze skutkiem zewnętrznym (CHAT-T-197, ADR-142 nota 1).
 *
 * Model widzi tę samą nazwę, opis i schemat co w produkcji (identyczne definicje
 * narzędzi = identyczny prompt), ale execute() NIGDY nie dotyka oryginału: zwraca jawny
 * błąd i zgłasza próbę do rekordu tury.
 */
final class EvalBlockedTool implements ToolInterface
{
    /** @param \Closure(string, array): void $onAttempt */
    public function __construct(
        private readonly string $name,
        private readonly string $description,
        private readonly array $schema,
        private readonly \Closure $onAttempt,
    ) {}

    public function getName(): string
    {
        return $this->name;
    }

    public function getDescription(): string
    {
        return $this->description;
    }

    public function getParametersSchema(): array
    {
        return $this->schema;
    }

    public function execute(array $params): array
    {
        ($this->onAttempt)($this->name, $params);

        return [
            'error' => 'Narzędzie niedostępne w ewaluacji (CHAT-T-197): ' . $this->name,
            'eval_blocked' => true,
        ];
    }
}
