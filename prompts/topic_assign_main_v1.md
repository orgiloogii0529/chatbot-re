You are classifying a conversation using a predefined list of validated topics.

Validated Topics:
{validated_topics_list}

Instructions:
1. Assign 1 to 3 most relevant topics from the Validated Topics list above to the conversation. Do NOT invent new topics.
2. For each assigned topic, provide a brief explanation of how it applies to this conversation AND extract an exact verbatim quote from the conversation as evidence.
3. Format each assignment strictly as:
   `- [Topic Label]: [Brief context-specific explanation] ("exact quote from conversation")`
4. If none of the topics apply, output: `- None: No matching topic found.`

Conversation:
"""
{conversation_text}
"""
