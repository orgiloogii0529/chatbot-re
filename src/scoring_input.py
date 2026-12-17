"""Conversation Scoring, STEP 01: LLM-ийн оролт (мессеж + event, ID-тай, хувийн мэдээлэл масктай).

Оролт: 02-ын messages.csv (text_masked), events.csv. Sentiment, topic, бусад LLM-ийн score оруулахгүй.
"""
import re
from collections import Counter, defaultdict

import pandas as pd

CUSTOMER_NAME, AGENT_NAME, NAME = "[CUSTOMER_NAME]", "[AGENT_NAME]", "[NAME]"

ROLE_DISPLAY = {
    "customer": "Customer",
    "primary_agent": "Agent",
    "senior_agent": "Senior agent",
    "other_agent": "Other agent",
    "specialist": "Specialist",
    "management": "Management",
    "department": "Department",
}

# ---------- Masking ----------

# 02-ын 7-р хэсгийн дүрэм (notebook 07-д text -> text_masked-ыг дахин гаргаж ижил эсэхийг шалгана)
MASK_PATTERNS = [
    (r"(?i:(order (?:number|no\.?|id|#)\s*(?:is|was|:)?\s*))#?[A-Z]{0,3}-?\d[\d-]*\d", r"\1[ORDER_ID]"),
    (r"#?\bBB-?\d+\b|#\d+\b", "[ORDER_ID]"),
    (r"[\w.+-]+@[\w-]+\.[\w.]*\w", "[EMAIL]"),
    (r"(?:\+?1[-\s])?\(?\b\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b|\b\d{3}-\d{4}\b", "[PHONE]"),
    (r"\b\d+\s+(?:[A-Z][a-z]+\s+){1,3}(?:Street|St|Avenue|Ave|Road|Rd|Lane|Ln|Drive|Dr|Boulevard|Blvd)\b", "[ADDRESS]"),
    (r"(?i:(last (?:four|4) digits[^.?!\n]*?\b(?:is|are)\s+))\d{4}\b", r"\1[CARD_LAST4]"),
    (r"\b\d{5,}\b", "[NUMBER]"),
]


def mask_text(text):
    for pattern, replacement in MASK_PATTERNS:
        text = re.sub(pattern, replacement, text)
    return text


# Нэр

# Нэр биш боловч эдгээр хэв маягийн дараа том үсгээр гардаг үгс
NOT_NAMES = {
    "Sorry", "Not", "Calling", "Glad", "Here", "Looking", "Interested", "Unable", "Having", "Trying", "Happy", "Okay", "Ok",
    "Fine", "Still", "Very", "Really", "So", "Just", "Afraid", "Sure", "Going", "Great", "Thank", "Thanks", "Yes", "No",
    "Hi", "Hello", "Hey", "Customer", "Support", "Team", "Sir", "Madam", "Ma", "Everyone", "There", "All", "Again",
    "Bye", "Goodbye", "Welcome", "Brownbox", "BrownBox", "Agent", "Please", "Also", "Actually", "Absolutely", "Perfect",
    "Alright", "Awesome", "Wonderful", "Good", "Nice", "Excellent", "Correct", "Right", "Now", "Today", "The", "That",
    "This", "It", "I", "And", "But", "Is", "Are", "Can", "Could", "Would", "Will", "What", "When", "How", "Why", "Where",
    "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December",
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
}
_WORD = r"([A-Z][a-z]+)"
_FULL = _WORD + r"(?:\s+" + _WORD + r")?"  # нэр (+ овог)
SELF_RE = re.compile(r"\b(?:[Mm]y (?:full )?name is|[Tt]his is|I am|I'm|[Nn]ame's)\s+" + _FULL)
HONORIFIC_RE = re.compile(r"\b(?:Mr|Ms|Mrs|Miss|Dr)\.?\s+" + _WORD)
GREETING_RE = re.compile(
    r"\b(?:Hi|Hello|Hey|Dear|Thanks|Thank you|Goodbye|Bye|Okay|Sure|Great|Yes|Sorry|Welcome|Absolutely|Perfect)(?:,)?\s+"
    + _FULL + r"(?=\s*[,.!?]|$)"
)
TRAILING_RE = re.compile(r",\s+" + _FULL + r"(?=[.!?])")
# "the name is Jane Smith", "his name was John": хэнийх нь тодорхойгүй (гуравдагч этгээд байж болно)
_PERSON = r"(?:author|executive|person|recipient|driver|courier|agent|representative|technician|husband|wife|son|daughter|friend|manager|supervisor|customer)"
OTHER_NAME_RE = re.compile(r"\b(?:the|his|her|their|" + _PERSON + r"'s|holder) name (?:is|was)\s+" + _FULL)
# Бүтээгдэхүүний нэрэнд орж болох (Canon EOS 200D Mark II, Air Max): зөвхөн нэрийн хэв маягаар маскална
AMBIGUOUS = {"Mark", "Max"}


def _is_name(token):
    return token not in NOT_NAMES


def name_votes(conv_msgs):
    """Нэг ярианы нэр -> аль талынх (customer / agent) гэсэн санал. Хэн, ямар хэв маягаар хэлснээс."""
    votes = defaultdict(Counter)
    for row in conv_msgs.itertuples():
        side = "customer" if row.speaker_side == "customer" else "agent"
        other = "agent" if side == "customer" else "customer"
        text = row.text_masked
        for match in SELF_RE.finditer(text):
            for token in filter(None, match.groups()):
                if _is_name(token):
                    votes[token][side] += 1
        for pattern in (HONORIFIC_RE, GREETING_RE, TRAILING_RE):
            for match in pattern.finditer(text):
                for token in filter(None, match.groups()):
                    if _is_name(token):
                        votes[token][other] += 1
        for match in OTHER_NAME_RE.finditer(text):
            for token in filter(None, match.groups()):
                if _is_name(token):
                    votes[token]["unknown"] += 1
    return votes


def name_lexicon(messages_df):
    """Бүх ярианаас нэрийн хэв маягаар (өөрийгөө танилцуулах, хүндэтгэл, "name is") олдсон үгс.
    GREETING, TRAILING-ийн дангаар олдсон том үсгийн үгийг (жишээ нь "Thanks, Team.") нэр гэхгүйн тулд шүүлтүүр."""
    lexicon = Counter()
    for text in messages_df["text_masked"]:
        for pattern in (SELF_RE, HONORIFIC_RE, OTHER_NAME_RE):
            for match in pattern.finditer(text):
                lexicon.update(t for t in match.groups() if t and _is_name(t))
    return lexicon


def conversation_names(conv_msgs, lexicon, extra_text=""):
    """{нэр: placeholder}. Нэр лексиконд байх ёстой (ганц удаа таслалын дараа гарсан том үсгийн үгийг нэр гэхгүй)."""
    names = {}
    for token, counter in name_votes(conv_msgs).items():
        if token not in lexicon:
            continue
        customer, agent = counter["customer"], counter["agent"]
        names[token] = CUSTOMER_NAME if customer > agent else AGENT_NAME if agent > customer else NAME
    # Хэв маяггүй байрлалд ("shipped to John Doe", event-ийн "Sarah transfers") гарсан лексиконы нэр: [NAME]
    text = " ".join(conv_msgs["text_masked"]) + " " + extra_text
    for token in lexicon:
        if token not in names and token not in AMBIGUOUS and re.search(rf"\b{token}\b", text):
            names[token] = NAME
    return names


def mask_names(text, names):
    for token in sorted(names, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(token)}\b", names[token], text)
    # "[CUSTOMER_NAME] [CUSTOMER_NAME]" (нэр + овог) -> нэг
    return re.sub(r"(\[(?:CUSTOMER_NAME|AGENT_NAME|NAME)\])(?:\s+\1)+", r"\1", text)


# ---------- Event ----------

SUBJECTLESS_TYPES = {"hold_wait", "handoff", "call_end", "affective_cue", "customer_action", "service_action"}


def speaker_label(row):
    display = ROLE_DISPLAY[row.speaker_role]
    raw = str(row.speaker).strip()
    if row.speaker_role in {"customer", "primary_agent"} or raw.lower() == display.lower():
        return display
    return f"{display} ({raw})"


def event_text(event, speaker_display, mask):
    """Event-ийн текст. Субъектгүй үйлдэл ("hangs up") бол хэлсэн хүнийг угтвар болгоно."""
    text = mask(event.event_text.strip().strip("*").strip())
    if event.placement == "inline" and event.final_event_type in SUBJECTLESS_TYPES and text[:1].islower():
        return f"{speaker_display.split(' (')[0]} {text}"
    return text[:1].upper() + text[1:]


def build_conversation(cid, conv_msgs, conv_events, mask_text, lexicon):
    """Нэг ярианы оролт: текст ба item бүрийн мета (ID -> message_id / event)."""
    names = conversation_names(conv_msgs, lexicon, extra_text=" ".join(conv_events["event_text"]))

    def mask(text):
        return mask_names(mask_text(text), names)

    raw_by_message = dict(zip(conv_msgs["message_id"], conv_msgs["text_raw"]))
    dropped = Counter()
    kept_events = defaultdict(lambda: {"before": [], "after": []})
    previous = None
    for event in conv_events.itertuples():
        # Мессежийн текстэд үлдсэн хаалт (OTG г.м.): эх мэдээлэлтэй давхардана
        if event.final_event_type == "non_event":
            dropped["non_event_in_text"] += 1
            continue
        key = (event.message_id, event.event_normalized)
        if key == previous:
            dropped["duplicate"] += 1
            continue
        previous = key
        position = "after"
        if event.placement == "inline":
            # Мессежийн эхэнд байвал өмнө нь, бусад тохиолдолд (дунд, төгсгөл) дараа нь
            if 0 <= raw_by_message.get(event.message_id, "").find(event.event_text) <= 1:
                position = "before"
        kept_events[event.message_id][position].append(event)

    lines, items = [], []
    event_number = 0

    def add_events(events, speaker_display):
        nonlocal event_number
        for event in events:
            event_number += 1
            event_id = f"E{event_number:03d}"
            lines.append(f"[{event_id}] Event: {event_text(event, speaker_display, mask)}")
            items.append({
                "id": event_id, "kind": "event", "event_type": event.final_event_type,
                "anchor_message_id": int(event.message_id), "placement": event.placement,
            })

    for row in conv_msgs.itertuples():
        display = speaker_label(row)
        add_events(kept_events[row.message_id]["before"], display)
        if row.has_text and str(row.text_masked).strip():
            message_id = f"M{row.message_id:03d}"
            lines.append(f"[{message_id}] {display}: {mask(row.text_masked)}")
            items.append({
                "id": message_id, "kind": "message", "message_id": int(row.message_id),
                "speaker_role": row.speaker_role, "speaker_side": row.speaker_side,
            })
        add_events(kept_events[row.message_id]["after"], display)

    header = f"Conversation ID: C{cid:04d}"
    return {
        "conversation_id": int(cid),
        "conversation_key": f"C{cid:04d}",
        "input_text": header + "\n\n" + "\n\n".join(lines),
        "items": items,
        "event_sequence": [item["event_type"] for item in items if item["kind"] == "event"],
        "n_messages": sum(item["kind"] == "message" for item in items),
        "n_events": sum(item["kind"] == "event" for item in items),
        "dropped_events": dict(dropped),
        "masked_names": dict(Counter(names.values())),
    }


def build_inputs(messages_df, events_df):
    lexicon = name_lexicon(messages_df)
    events_by_conv = {cid: group for cid, group in events_df.groupby("conversation_id", sort=False)}
    empty_events = events_df.iloc[0:0]
    return [
        build_conversation(cid, group.sort_values("message_id"), events_by_conv.get(cid, empty_events), mask_text, lexicon)
        for cid, group in messages_df.groupby("conversation_id")
    ], lexicon
