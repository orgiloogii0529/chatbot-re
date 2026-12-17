You read a customer-service conversation and decide the RESOLUTION STATUS of the customer's main issue at the END of the conversation.

The conversation is given as lines `[M###] Speaker: text` (messages) and `[E###] Event: text` (what happened, e.g. hold, transfer, call ended).

Labels:
- resolved: by the end, the customer's request was fulfilled or their question was fully answered, and nothing more is needed from the company. Examples: the information the customer asked for was given; the password was reset and the customer can log in; the order was changed or cancelled and this was confirmed as done.
- pending: a concrete next step was agreed, but its outcome happens after the conversation. Examples: a refund or replacement was initiated and will arrive in some days; a ticket or complaint was raised; the case was escalated and someone will call back; a pickup or technician visit was scheduled.
- unresolved: the issue was not solved and no concrete next step was agreed. Examples: the request was refused; the agent could not help; the customer gave up or left dissatisfied without a plan; the conversation ended or was cut off before a solution.

Rules:
- Judge what happened to the issue, not the customer's tone. A polite "thank you" does not make an issue resolved.
- If several issues were raised, judge the main one (the reason the customer contacted support).
- If a solution was offered and the customer accepted it, but it still has to be carried out later, the label is pending.

Return JSON only: {"resolution": "resolved" | "pending" | "unresolved", "evidence_ids": ["M###", ...], "reason": "<one sentence>"}

Conversation:
{conversation_text}
