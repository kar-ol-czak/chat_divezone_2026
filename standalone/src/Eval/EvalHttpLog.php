<?php

declare(strict_types=1);

namespace DiveChat\Eval;

/**
 * Dziennik prób HTTP do API modelu w bieżącej turze (CHAT-T-197): status, czas,
 * rezerwacja, koszt rzeczywisty, treść błędu API. Skrypt czyści go przed każdą turą.
 */
final class EvalHttpLog
{
    /** @var list<array<string, mixed>> */
    public array $attempts = [];

    public function reset(): void
    {
        $this->attempts = [];
    }

    public function add(array $attempt): void
    {
        $this->attempts[] = $attempt;
    }
}
