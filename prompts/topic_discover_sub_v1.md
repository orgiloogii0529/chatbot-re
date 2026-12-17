You are analyzing conversations that all belong to the broad parent category: "{parent_topic_label}: {parent_topic_description}".

Task: Identify specific, fine-grained SUBTOPICS within this parent category based on the conversation below. Either assign it to an existing subtopic OR create a new subtopic.

Rules:
1. Format strictly as: `[Subtopic Label]: [One-sentence specific description]`
2. Do NOT repeat the broad parent topic ({parent_topic_label}); focus on the specific sub-issue or sub-theme discussed.
3. Keep subtopics generalizable across multiple conversations (avoid single-user specifics).

Current subtopics under "{parent_topic_label}":
{existing_subtopics}

Conversation:
"""
{conversation_text}
"""

Output:
- `EXISTING: [Subtopic Label]` OR `NEW: [Subtopic Label]: [One-sentence specific description]`
