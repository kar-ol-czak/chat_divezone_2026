<?php

declare(strict_types=1);

namespace DiveChat\Eval;

use DiveChat\Tools\ToolRegistry;

/**
 * Rejestr narzędzi ewaluacji budowany z PRODUKCYJNEGO rejestru (CHAT-T-197).
 *
 * Fail-closed: narzędzie bez klasyfikacji w config/eval_tool_policy.php = wyjątek na
 * starcie. `read` → ta sama instancja co w produkcji. `external_effect` → EvalBlockedTool.
 * Kolejność narzędzi zachowana (wpływa na prompt i cache).
 */
final class EvalToolPolicy
{
    public const READ = 'read';
    public const EXTERNAL = 'external_effect';

    /** @param array<string, array{class: string, why: string}> $policy */
    public function __construct(private readonly array $policy) {}

    public static function fromConfig(string $path): self
    {
        $policy = require $path;
        if (!is_array($policy) || $policy === []) {
            throw new \RuntimeException("EvalToolPolicy: pusty lub zły plik {$path}");
        }
        foreach ($policy as $name => $entry) {
            if (!in_array($entry['class'] ?? null, [self::READ, self::EXTERNAL], true)) {
                throw new \RuntimeException("EvalToolPolicy: zła klasa narzędzia {$name}");
            }
        }

        return new self($policy);
    }

    public function classOf(string $toolName): ?string
    {
        return $this->policy[$toolName]['class'] ?? null;
    }

    /**
     * @param \Closure(string, array): void $onBlockedAttempt
     */
    public function buildRegistry(ToolRegistry $production, \Closure $onBlockedAttempt, bool $noTools = false): ToolRegistry
    {
        $definitions = $production->getToolDefinitions();

        $unclassified = [];
        foreach ($definitions as $def) {
            if ($this->classOf($def['name']) === null) {
                $unclassified[] = $def['name'];
            }
        }
        if ($unclassified !== []) {
            throw new \RuntimeException(
                'EvalToolPolicy: narzędzia bez klasyfikacji (fail-closed): ' . implode(', ', $unclassified)
                . ' — dopisz je do config/eval_tool_policy.php',
            );
        }

        $registry = new ToolRegistry();
        if ($noTools) {
            return $registry; // mutant `no-tools`: model nie dostaje żadnego narzędzia
        }

        foreach ($definitions as $def) {
            $name = $def['name'];
            if ($this->classOf($name) === self::READ) {
                $registry->register($production->get($name));
                continue;
            }
            $registry->register(new EvalBlockedTool($name, $def['description'], $def['parameters'], $onBlockedAttempt));
        }

        return $registry;
    }

    /**
     * Kontrola po zbudowaniu: w rejestrze nie ma żadnej PRODUKCYJNEJ instancji narzędzia
     * z klasy external_effect. Zwraca listę naruszeń (pusta = OK).
     *
     * @return list<string>
     */
    public function violations(ToolRegistry $evalRegistry): array
    {
        $bad = [];
        foreach ($evalRegistry->getToolDefinitions() as $def) {
            $name = $def['name'];
            $class = $this->classOf($name);
            if ($class === null) {
                $bad[] = "{$name}: brak klasyfikacji";
            } elseif ($class === self::EXTERNAL && !$evalRegistry->get($name) instanceof EvalBlockedTool) {
                $bad[] = "{$name}: external_effect bez atrapy";
            }
        }

        return $bad;
    }
}
