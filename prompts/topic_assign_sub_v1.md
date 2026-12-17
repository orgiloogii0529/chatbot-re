You are classifying a conversation that belongs to the main topic "{parent_topic_label}: {parent_topic_description}" using a predefined list of validated subtopics of that main topic.

Validated Subtopics:
{validated_subtopics_list}

Instructions:
1. Assign the single most relevant subtopic from the Validated Subtopics list above to the conversation. Do NOT invent new subtopics.
2. Provide a brief explanation of how it applies to this conversation AND extract an exact verbatim quote from the conversation as evidence.
3. Format the assignment strictly as:
   `- [Subtopic Label]: [Brief context-specific explanation] ("exact quote from conversation")`
4. If none of the subtopics apply, output: `- None: No matching subtopic found.`

Conversation:
"""
{conversation_text}
"""
