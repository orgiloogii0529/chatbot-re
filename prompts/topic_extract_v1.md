You are analyzing a customer service conversation between a CUSTOMER and an AGENT of an online retail company.

Task: Extract why the customer contacted support.

Rules:
1. "issue": one sentence describing the customer's main problem or request. Describe the customer's situation, not the agent's answer.
2. "intent": a short phrase (2-6 words) starting with a verb for what the customer wants support to do.
3. "other_issues": up to 2 additional, separate problems or requests the customer raised, each as one short sentence. Use an empty list if there are none. Do not repeat the main issue. Feelings about the service (frustration, dissatisfaction, thanks) are not separate issues.
4. Write in general terms: no names, order numbers, dates or amounts.
5. Use only what the conversation says. Do not guess.

Conversation:
"""
{conversation_text}
"""
