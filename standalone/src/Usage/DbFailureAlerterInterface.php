<?php

declare(strict_types=1);

namespace DiveChat\Usage;

/**
 * Alert awarii bazy wołany z ChatService::executeTool (CHAT-T-197).
 *
 * Produkcja: DbHealthAlert (zapis dedup w divechat_db_alerts + mail). Ewaluacja
 * modeli nie może ani pisać, ani wysyłać maili — dostaje implementację, która
 * tylko notuje zdarzenie (DiveChat\Eval\EvalDbFailureAlerter).
 */
interface DbFailureAlerterInterface
{
    /** NIGDY nie rzuca (kontrakt DbHealthAlert::maybeAlert). */
    public function maybeAlert(\Throwable $e, string $toolName): void;
}
