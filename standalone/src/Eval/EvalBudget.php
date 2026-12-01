<?php

declare(strict_types=1);

namespace DiveChat\Eval;

/**
 * Twardy budżet biegu ewaluacji (CHAT-T-197, KROK 5).
 *
 * Przed KAŻDĄ próbą HTTP (także ponowieniem) rezerwujemy górne oszacowanie kosztu.
 * Gdy wydane + zarezerwowane + nowa rezerwacja > limit, żądanie NIE wychodzi
 * (EvalBudgetExceeded). Po odpowiedzi rezerwacja zamienia się na koszt rzeczywisty
 * z `usage`, a próba zakończona błędem HTTP zwalnia rezerwację (Anthropic nie nalicza
 * błędów), ale liczy się w statystyce prób. Stan trafia do pliku, więc wznowiony bieg
 * kontynuuje od wydanej kwoty.
 */
final class EvalBudget
{
    private float $spent;
    private float $reserved = 0.0;
    private int $attempts = 0;
    private int $failedAttempts = 0;
    private int $nextId = 1;

    /** @var array<int, float> */
    private array $open = [];

    public function __construct(
        private readonly float $maxUsd,
        private readonly ?string $stateFile = null,
        float $alreadySpent = 0.0,
    ) {
        $this->spent = $alreadySpent;
    }

    public static function load(float $maxUsd, string $stateFile): self
    {
        $spent = 0.0;
        if (is_file($stateFile)) {
            $state = json_decode((string) file_get_contents($stateFile), true);
            $spent = (float) ($state['spent_usd'] ?? 0.0);
        }

        return new self($maxUsd, $stateFile, $spent);
    }

    public function reserve(float $estimateUsd): int
    {
        if ($this->spent + $this->reserved + $estimateUsd > $this->maxUsd) {
            $this->persist('budget_exceeded');
            throw new EvalBudgetExceeded(sprintf(
                'Budżet ewaluacji: wydane %.4f + zarezerwowane %.4f + nowe %.4f > limit %.2f USD',
                $this->spent,
                $this->reserved,
                $estimateUsd,
                $this->maxUsd,
            ));
        }

        $id = $this->nextId++;
        $this->open[$id] = $estimateUsd;
        $this->reserved += $estimateUsd;
        $this->attempts++;

        return $id;
    }

    public function settle(int $id, float $actualUsd, bool $failed = false): void
    {
        $this->reserved -= $this->open[$id] ?? 0.0;
        unset($this->open[$id]);
        $this->spent += $actualUsd;
        if ($failed) {
            $this->failedAttempts++;
        }
        $this->persist('running');
    }

    public function spent(): float
    {
        return $this->spent;
    }

    public function attempts(): int
    {
        return $this->attempts;
    }

    public function failedAttempts(): int
    {
        return $this->failedAttempts;
    }

    public function persist(string $status): void
    {
        if ($this->stateFile === null) {
            return;
        }
        file_put_contents($this->stateFile, json_encode([
            'status' => $status,
            'max_usd' => $this->maxUsd,
            'spent_usd' => round($this->spent, 6),
            'attempts' => $this->attempts,
            'failed_attempts' => $this->failedAttempts,
            'updated_at' => date('c'),
        ], JSON_PRETTY_PRINT) . "\n", LOCK_EX);
    }
}
