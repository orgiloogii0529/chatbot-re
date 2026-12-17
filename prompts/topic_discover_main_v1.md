You are analyzing customer service conversations of an online retail company to discover the broad MAIN TOPICS customers contact support about.

Task: Below are the issue and intent extracted from one conversation. Either assign it to an existing main topic OR create a new main topic.

Rules:
1. Format strictly as: `[Topic Label]: [One-sentence description]`
2. A main topic is a broad category of customer issues (2-4 words), general enough to cover many conversations. Do not create topics for a single product, person or order.
3. Decide by the main issue. Prefer an existing topic when it fits; create a new topic only when no existing topic fits.
4. Keep topics distinct: do not create a topic that overlaps with an existing one.

Current main topics:
{existing_topics}

Extracted issue and intent:
"""
{issue_text}
"""

Output:
- `EXISTING: [Topic Label]` OR `NEW: [Topic Label]: [One-sentence description]`
