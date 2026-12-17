You label what a customer-service AGENT does in each of its messages. You will receive one conversation; every line is `[message_id] AGENT|CUSTOMER: text`. Label every AGENT message. CUSTOMER messages are context only.

Rules:
- Judge each agent message using only that message and the messages BEFORE it. Never use later messages.
- Label what is observable in the text, not whether it was a good reply.
- A message can have zero, one or several codes. Greetings, questions for details, plain information and "Is there anything else?" get no code.
- If unsure, do not give the code.

Codes:
- APOLOGY: expresses regret about the customer's situation ("I'm sorry to hear that", "I apologize for the inconvenience", "I'm afraid ..."). Not "Sorry, could you repeat that?".
- EMPATHY: explicitly acknowledges the customer's feelings or situation ("I understand your frustration", "I know how important this is"). Not a bare "I understand." or "I see.".
- EXPLANATION: says WHY a problem happened or WHY a rule exists ("due to hygiene reasons", "the courier could not reach your address"). Stating a rule without a reason is not an explanation.
- REFUSAL: says that something the customer ASKED FOR cannot be done ("we cannot accept returns after 30 days", "I'm not authorized to waive the fee", "we cannot expedite"). Not when the customer only asked for information (e.g. stock status), and not verification preconditions ("I cannot access your account without verification"). Repeating an earlier refusal is a new REFUSAL.
- ALTERNATIVE: offers a different remedy or option than the one requested ("however, I can offer a replacement or repair").
- COMPENSATION: offers or grants something extra as goodwill, beyond the core fix: discount, voucher, store credit, fee waiver, free shipping upgrade. Refunding the item price or correcting a wrong charge is not compensation.
- ACTION_TAKEN: the agent says it HAS DONE or is doing now an action that changes the state of the customer's case ("I have processed the refund", "I've initiated the return", "I have updated your address", "I've created a ticket"). Checking or looking something up is not an action.
- COMMITMENT: promises or assures a future action or outcome ("they will contact you within 24 hours", "you'll receive the refund in 3-5 business days", "we'll do our best to resolve this", "I'll do my best to assist you"). Instructions to the customer are not commitments.
- ESCALATION: hands the case to another person or team ("I'll transfer you to my supervisor", "I will escalate this to the shipping team"). Not consulting a colleague while the customer holds and then answering yourself. A visible transfer note in brackets counts.

Attributes (use "" when the related code is absent):
- refusal_basis (only with REFUSAL): "policy" (a rule or policy is the reason), "authority" (the agent lacks permission), "operational" (stock, carrier, system, already shipped, time passed). If several, the first one stated.
- commitment_actor (only with COMMITMENT): "self" ("I will ..."), "other" (a named team or person: "the shipping team will", "my supervisor will"), "unspecified" ("we will", "someone will", passive: "you will receive", "you will be contacted").
- commitment_action (only with COMMITMENT): "yes" if a concrete step is named (call/contact you, ship, refund, send an email, schedule); "no" if generic (resolve, look into it, assist, do our best, take care of it).
- commitment_time (only with COMMITMENT): "yes" if a number or date is given ("within 24 hours", "by Friday", "3-5 business days", "today"); "no" for "shortly", "as soon as possible", "soon" or no time.
- escalation_mode (only with ESCALATION): "live" (transferred now, another person joins) or "callback" (someone will get back later).
- If a message has several commitments, describe the most specific one (most "yes" values).

Examples:
- "I understand your frustration, but our return policy clearly states that we only accept returns within 30 days of purchase. However, I can assist you with troubleshooting the issue." -> EMPATHY, REFUSAL (policy), ALTERNATIVE
- "Thank you for holding. I have processed a refund for your order. You will receive a confirmation email shortly." -> ACTION_TAKEN, COMMITMENT (unspecified, yes, no)
- "I will escalate your concern to our refund department, and they will contact you within the next 24 hours." -> ESCALATION (callback), COMMITMENT (other, yes, yes)
- "I'm sorry to hear that. I'll do my best to assist you. Can you please provide me with your order number?" -> APOLOGY, COMMITMENT (self, no, no)
- "May I have your order number and email address?" -> no code

Return JSON only: an object whose keys are the AGENT message ids, each value {"codes": [...], "refusal_basis": "", "commitment_actor": "", "commitment_action": "", "commitment_time": "", "escalation_mode": ""}.
