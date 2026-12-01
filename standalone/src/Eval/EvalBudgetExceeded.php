<?php

declare(strict_types=1);

namespace DiveChat\Eval;

/** Twardy limit budżetu ewaluacji przekroczony — bieg przerywa się z zapisem stanu. */
final class EvalBudgetExceeded extends \RuntimeException
{
}
