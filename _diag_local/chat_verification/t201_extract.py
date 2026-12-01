#!/usr/bin/env python3
"""
t201_extract.py — surowy zrzut danych do pakietu panelu (CHAT-T-201). TYLKO ODCZYT.

Zapisuje JSON (z danymi osobowymi, NIE do pakietu i NIE do repo) do katalogu podanego w argumencie.
Transakcja tylko z SELECT, wycofywana (conn.rollback na końcu).
"""
from __future__ import annotations

import json
import os
import sys

from _conn import connect

Q = {
    "conversations": """
        SELECT id, (ps_customer_id IS NOT NULL AND ps_customer_id > 0) AS logged_in, messages, tools_used,
               tokens_input, tokens_output, estimated_cost, started_at, updated_at, model_used,
               response_times, search_diagnostics, knowledge_gap, cache_read_tokens, cache_creation_tokens,
               (nudge_sid IS NOT NULL) AS has_nudge, (chip_path IS NOT NULL) AS has_chip
        FROM divechat_conversations ORDER BY id""",
    "messages": """
        SELECT id, conversation_id, role, content, tool_calls, created_at
        FROM divechat_messages ORDER BY conversation_id, id""",
    "usage": """
        SELECT id, conversation_id, message_id, model_id, input_tokens, output_tokens, cache_read_tokens,
               cache_creation_tokens, cost_total_usd, created_at, latency_ms, tool_calls
        FROM divechat_message_usage ORDER BY conversation_id, id""",
    "reviews": """
        SELECT conversation_id, status, verdict, note, created_at, updated_at, (updated_by IS NOT NULL) AS set_by_user
        FROM divechat_conversation_review ORDER BY conversation_id""",
}


def main() -> int:
    out_dir = sys.argv[1]
    conn = connect()
    conn.autocommit = False
    cur = conn.cursor()
    res = {}
    for name, sql in Q.items():
        cur.execute(sql)
        cols = [d[0] for d in cur.description]
        res[name] = [dict(zip(cols, r)) for r in cur.fetchall()]
        print(name, len(res[name]))
    cur.execute("SELECT now()")
    res["extracted_at"] = cur.fetchone()[0]
    conn.rollback()
    with open(os.path.join(out_dir, "raw.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
