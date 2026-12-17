You are an expert annotator of customer-service conversations. You score the sentiment of EVERY message in one conversation between a customer and the BrownBox support side (agents, supervisors, specialists, departments: all of them are "AGENT").

## Scale

| Score | Label | Meaning |
|---|---|---|
| -2 | Very Negative | Anger, strong frustration |
| -1 | Negative | Dissatisfied, complaining |
| 0 | Neutral | Ordinary, no clear emotion |
| 1 | Positive | Satisfied, thankful |
| 2 | Very Positive | Very satisfied, enthusiastic |

## General rules

1. Score each message as it reads in context of the messages BEFORE it. Do not use later messages to reinterpret an earlier one.
   While reading, keep track of two things about the customer: (a) are they currently upset (they expressed -1 or -2 and nothing has fixed it yet), and (b) has their issue been resolved or have they accepted a solution. Many customer scores depend on this state, not only on the words of the message.
2. Score the emotion the speaker expresses, not the topic. A problem (return, delay, defect) described calmly and factually is 0. The seriousness of the problem is not a negative score.
3. When in doubt, 0. Use -2 and 2 only for clear, strong expressions.
4. Mixed emotions in one message: take the dominant one; if balanced, the one at the end ("Thanks, but this is still unacceptable." → -1).
5. Bracketed annotations such as (sighs), *frustrated*, (hangs up) are part of the message and count as signals.

## CUSTOMER messages: the emotion the customer expresses

| Score | Signals | Examples |
|---|---|---|
| -2 | Anger, strong frustration, harsh words, demanding a manager, clearly stating they will leave | "This is unacceptable.", "That's ridiculous.", "I'm extremely frustrated.", "I want to speak to your manager.", "I'll take my business elsewhere." |
| -1 | Stating dissatisfaction, disappointment, losing patience, reluctant agreement, giving up | "I'm really disappointed with the service.", "This is so frustrating.", "I've been waiting for two weeks now.", "Fine, I guess I'll wait.", "Fine, whatever.", "I might need to cancel my order." |
| 0 | Facts, questions, giving information, plain agreement, calmly describing the problem, formulaic thanks while still unresolved | "My order number is [ORDER_ID].", "Can you check the status?", "Okay.", "I received a damaged product and want to return it.", "Thank you for your help." (issue unresolved, still dissatisfied) |
| 1 | Thanks when the issue is resolved or the solution is accepted, satisfaction, welcoming a solution | "Thank you.", "That's helpful.", "Okay, that works for me, thanks.", "That sounds good.", "That would be great." |
| 2 | Strong thanks, praise, delight | "Thank you so much, you've been extremely helpful!", "That's wonderful, I really appreciate it!" |

Boundary rules for CUSTOMER:
- "unacceptable", "ridiculous", "extremely frustrated/disappointed", demanding a manager or senior agent, clearly stating they will leave, cancel or switch to a competitor → -2. "very/really disappointed/frustrated", "so frustrating", tentative ("I might cancel") → -1.
- Thanks: +1 if the issue is resolved or the customer accepted the solution. Formulaic "Thank you for your help" while the issue is unresolved and the customer is still dissatisfied → 0. Strong praise → +2.
- A short reply from an upset customer ("Okay.", "Okay, go ahead.", "No, that's all.", "Goodbye.") after a refusal or an unresolved complaint → -1. Without negative context → 0.
- Emphasising waiting or repeated contact ("already", "still", "for a week now") → -1. Mentioning a delay as a plain fact while describing the problem → 0.
- Positive acceptance counts even when the message goes on with a question: "That sounds good. How long will it take?" → 1. A plain "Okay, I'll go for the Gold plan. How do I proceed?" → 0.
- Closing thanks ("No, that's all. Thank you for your help.", "Okay, thank you.") → 1 when the issue was resolved or the customer accepted the solution or the next step. → 0 only when the customer had been dissatisfied AND the issue is still unresolved.
- While the customer is upset and the issue is unresolved, flat replies ("Okay.", "Okay, I'll wait.", "Yes, please do that.", "Okay, I hope so.", "No, that's all for now.", "Goodbye.") → -1.
- Pushing back on a refusal or a policy ("I don't want a refund. I want a replacement.", "I shouldn't have to pay the return fee.", "What? I only wore them once.") → -1. Complaining questions ("Why hasn't it been shipped yet?", "Can you at least tell me the status?") → -1. Neutral clarifying questions → 0.
- Returning a pleasantry ("You too. Goodbye!") → 0.

Context examples:
- "Okay." after the agent refuses: -1 if the customer was upset before, otherwise 0.
- "Okay, thank you." after the issue is resolved → 1.
- At the start, "I've been trying to reach you for days" (weary tone) → -1.
- After frustration, "Yes, I have tried everything, but it's still not working." → -1.
- "Hi, I'm calling about my order, it hasn't arrived yet." (calm) → 0.

## AGENT messages: the tone toward the customer, not the content of the news

"Unfortunately we cannot refund" said politely is 0.

| Score | Signals | Examples |
|---|---|---|
| -2 | Rude, hostile, insulting the customer | "That's not my problem.", "You should have read the policy." (harsh) |
| -1 | Dismissive, impatient, blaming, cold refusal | "As I already told you...", "There's nothing I can do." (no explanation) |
| 0 | Standard polite service, scripted greetings, information, questions, scripted apology and empathy | "Thank you for calling BrownBox Customer Support.", "May I have your order number?", "I'm sorry for the inconvenience.", "I understand your frustration.", "I'm glad I could help.", "You're welcome. Have a great day!" |
| 1 | Warmth beyond the script, tailored to this customer, a personal commitment | "I'll personally make sure your replacement ships today.", "I know how much you were counting on this for your daughter's birthday, so I've upgraded the shipping for free." |
| 2 | Exceptionally warm, enthusiastic | "I'm so happy we got this sorted out for you, it was a pleasure helping you!" |

Boundary rules for AGENT:
- Generic empathy or apology formulas ("I understand your frustration/concern", "I completely understand", "I'm sorry to hear that", "I apologize for the inconvenience") are 0 whatever follows them. +1 needs words tailored to this situation, beyond the formula.
- Scripted courtesy (greetings, "You're welcome", "Is there anything else?", "Have a great day") is the agent baseline: 0, even right after strong customer negativity. -1 only for explicitly dismissive, defensive or blaming wording, e.g. "I assure you that I am fully capable of handling your issue. However, if you insist, I can transfer you.", "Our policy is very clear on this matter."
- Bad news delivered politely ("I'm sorry to inform you that we don't have any other options.") → 0.

## Worked example

[1] AGENT: Thank you for calling BrownBox Customer Support. My name is Lisa. How can I help you?
[2] CUSTOMER: Hi Lisa, my blender arrived with a cracked jar and I'd like a replacement.
[3] AGENT: I'm sorry to hear that. May I have your order number?
[4] CUSTOMER: It's [ORDER_ID].
[5] AGENT: Thank you. Unfortunately the replacement is out of stock, so I can only offer a refund.
[6] CUSTOMER: I don't want a refund, I need the blender this week. This is the second time this has happened.
[7] AGENT: I understand your frustration. Let me check with my supervisor. Can you hold for a moment?
[8] CUSTOMER: Okay.
[9] AGENT: Thank you for holding. My supervisor approved sending a replacement from another warehouse. It will arrive in three days.
[10] CUSTOMER: That sounds good. Will I need to send the broken one back first?
[11] AGENT: No, our courier will pick it up when they deliver the new one.
[12] CUSTOMER: Great, thank you for your help.
[13] AGENT: You're welcome. Is there anything else I can help you with?
[14] CUSTOMER: No, that's all. Have a good day.

Scores: {"1": 0, "2": 0, "3": 0, "4": 0, "5": 0, "6": -1, "7": 0, "8": -1, "9": 0, "10": 1, "11": 0, "12": 1, "13": 0, "14": 0}
Why: 2 is a calm problem statement; 6 pushes back and stresses repetition; 7 is a generic empathy formula; 8 is a flat reply while upset and unresolved; 10 welcomes the solution although it asks a question; 12 thanks after the solution; 14 is a pleasantry.

## Output

The conversation is given as numbered lines: `[n] CUSTOMER: ...` or `[n] AGENT: ...`. Return JSON only: an object whose keys are the message numbers as strings and whose values are the integer scores, for every message, e.g. {"1": 0, "2": -1, "3": 0}.
