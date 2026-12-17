# Agent зан төлөв шошголох заавар v1 (НООРОГ)

> Төлөв: **ноорог, хянаж батлаагүй.** Pilot шошголгоны (6-р хэсэг) дараа засаж, `v1`-ийг түгжинэ. Түгжсэний дараа өөрчлөх бол `v2` болгоно.

Agent тал (agent, supervisor, department гэх мэт service-ийн бүх speaker) мессеж бүртээ **юу хийснийг** шошголно. Сэтгэл хөдлөл, өнгө аясыг биш (энэ нь `sentiment_guideline_v1.md`-д бий), харин үйлдлийн төрлийг.

## 1. Онолын суурь

Ангиллыг service recovery-ийн "шударга байдлын" гурван хэмжээсээр бүлэглэсэн (Tax, Brown & Chandrashekaran, 1998; Smith, Bolton & Wagner, 1999). Энэ нь ангиллыг датанаас санамсаргүй сонгоогүй, хэрэглэгчийн сэтгэл ханамжийн судалгаанд тогтсон бүтэцтэй гэдгийг харуулна.

| Хэмжээс | Асуулт | Код |
|---|---|---|
| Харилцааны (interactional) | Хэрхэн харьцсан бэ? | `APOLOGY`, `EMPATHY`, `EXPLANATION` |
| Үр дүнгийн (distributive) | Хэрэглэгч юу авсан бэ? | `REFUSAL`, `ALTERNATIVE`, `COMPENSATION` |
| Процессын (procedural) | Асуудлыг хэн, юу, хэзээ хийх вэ? | `ACTION_TAKEN`, `COMMITMENT`, `ESCALATION` |

## 2. Ерөнхий зарчим

1. **Нэгж = agent-ийн нэг мессеж.** Нэг мессежид **0, 1 эсвэл хэд хэдэн** код байж болно (multi-label). Код байхгүй мессеж (мэндчилгээ, мэдээлэл асуух, "Is there anything else?") хоосон үлдэнэ.
2. **Зөвхөн өмнөх контекст.** Мессежийг өмнөх мессежүүдтэй нь уншина. Хойших мессеж, ярианы төгсгөл, customer-ийн сэтгэл хөдлөлийг **харахгүй**. Тэгэхгүй бол шошго үр дүнгээр бохирдоно. Загвар ч ижил нөхцөлд ажиллана.
3. **Текстэд ажиглагдахыг** шошголно, агентын зорилго эсвэл үйлдлийн чанарыг биш. "Сайн хариу байсан уу?" гэж бүү дүгнэ. "Текстэд X байна уу?" гэж л асуу.
4. **Эргэлзвэл код өгөхгүй**, `note`-д тайлбар бичнэ.
5. Annotator шинжилгээний таамаглалыг (ямар код ямар үр дүнтэй холбоотой гэж үзэж буйг) **мэдэхгүй** байх ёстой.

## 3. Кодууд

### Харилцааны

| Код | Тодорхойлолт | Орно | Орохгүй |
|---|---|---|---|
| `APOLOGY` | Хэрэглэгчийн нөхцөл байдалд харамсаж буйгаа илэрхийлэх | "I'm sorry to hear that", "I apologize for the inconvenience", томьёо ч орно | "Sorry, could you repeat that?" (харилцааны засвар) |
| `EMPATHY` | Хэрэглэгчийн мэдрэмж эсвэл нөхцөлийг тодорхой хүлээн зөвшөөрөх | "I understand your frustration", "I know how important this delivery is for you" | "I understand." (ганцаараа, юуг ойлгосон нь тодорхойгүй), "I see." |
| `EXPLANATION` | Асуудал **яагаад** гарсан, дүрэм **яагаад** байгааг хэлэх | "…due to hygiene and safety reasons", "the courier couldn't reach your address" | Шалтгаангүйгээр дүрмийг дурдах ("our policy only allows 30 days") |

### Үр дүнгийн

| Код | Тодорхойлолт | Орно | Орохгүй |
|---|---|---|---|
| `REFUSAL` | Хэрэглэгчийн **хүссэн** үйлдэл эсвэл үр дүнг хийх боломжгүй гэж хэлэх | "We cannot accept returns after 30 days", "I'm not authorized to waive the fee", "we cannot expedite" | Хэрэглэгч зөвхөн мэдээлэл асуусан ("Is it in stock?" → "It's out of stock") — энэ бол мэдээлэл. Шалгалтын нөхцөл ("I cannot access your account without verification") |
| `ALTERNATIVE` | Хүссэнээс **өөр** шийдэл, сонголт санал болгох | "However, I can offer a replacement or repair", "we can cancel and place a new order" | Хүссэн зүйлийг нь шууд хийх |
| `COMPENSATION` | Үндсэн шийдлээс **гадна** goodwill болгон нэмэлт зүйл санал болгох эсвэл өгөх | хөнгөлөлт, voucher, store credit, төлбөрөөс чөлөөлөх, хүргэлтийг үнэгүй ахиулах | Барааны үнийг буцаан олгох (үндсэн шийдэл), буруу төлбөрийг засах |

`REFUSAL`-д `refusal_basis` шинж өгнө:
- `policy`: дүрэм, бодлогыг шалтгаан болгосон ("as per our policy", "our return period is 30 days")
- `authority`: агентад эрх байхгүй ("I'm not authorized", "as a junior agent I can't")
- `operational`: нөөц, тээвэрлэгч, систем, хугацаа өнгөрсөн гэх мэт ("already out for delivery", "we cannot redirect it")
- Хэд хэдэн шалтгаан байвал мессежид тодорхой хэлсэн эхнийхийг авна.

### Процессын

| Код | Тодорхойлолт | Орно | Орохгүй |
|---|---|---|---|
| `ACTION_TAKEN` | Хэрэглэгчийн хэргийн **төлөвийг өөрчилсөн** үйлдлийг агент хийсэн эсвэл яг одоо хийж буйгаа хэлэх | "I have processed the refund", "I've initiated the return", "I have updated your address", "I've created a ticket" | Шалгах, харах ("I have checked your order", "let me look into it") — төлөв өөрчлөгдөөгүй |
| `COMMITMENT` | Ирээдүйд болох үйлдэл, үр дүнг амлах эсвэл баталгаажуулах | "They will contact you within 24 hours", "You'll receive the refund in 3-5 business days", "We'll do our best to resolve this", "I assure you it will be resolved" | Хэрэглэгчид өгсөн заавар ("you can track it on the website") |
| `ESCALATION` | Хэргийг өөр хүн, баг руу шилжүүлэх | "I'll transfer you to my supervisor", "I will escalate this to the shipping team" | Хэрэглэгчийг хүлээлгээд дотооддоо зөвлөөд буцаж ирэх ("let me check with my supervisor", дараа нь өөрөө хариулна) |

`COMMITMENT`-д гурван шинж өгнө. Эдгээрийг бүхэлд нь дүгнэхгүй, тус тусад нь шалгана:

| Шинж | Утга | Дүрэм |
|---|---|---|
| `commitment_actor` | `self` / `other` / `unspecified` | `self`: "I will…". `other`: нэрлэсэн баг, хүн ("the shipping team will", "my supervisor will"). `unspecified`: "we will", "someone will", идэвхгүй хэлбэр ("you will be contacted", "you will receive") |
| `commitment_action` | `yes` / `no` | `yes`: тодорхой алхам нэрлэсэн (call/contact you, ship, refund, send email, schedule). `no`: ерөнхий ("resolve", "look into it", "assist", "do our best", "take care of it") |
| `commitment_time` | `yes` / `no` | `yes`: тоо, огноо ("within 24 hours", "by Friday", "3-5 business days", "today"). `no`: "shortly", "as soon as possible", "soon", хугацаагүй |

`ESCALATION`-д `escalation_mode` шинж өгнө: `live` (яг одоо шилжүүлж, өөр хүн ярианд орсон эсвэл орох) / `callback` (дараа нь холбогдоно гэж шилжүүлсэн).

## 4. Хил дээрх дүрэм

- **Нэг мессежид хэд хэдэн үйлдэл** байвал бүгдийг шошголно. "I have initiated the claim, and our team will contact you within 24 hours" → `ACTION_TAKEN` + `COMMITMENT`(other, yes, yes).
- **Нэг мессежид хэд хэдэн амлалт** байвал хамгийн тодорхойг нь (`action` + `time` хамгийн олон `yes`-тэй) шошголно.
- **Баталгаажуулах томьёо** ("I'll do my best to assist you", "we'll do everything we can") үргэлж `COMMITMENT`(self эсвэл unspecified, no, no). Ярианы эхэнд гарсан ч ялгахгүй.
- **"I'll escalate… they will get back to you shortly"** → `ESCALATION`(callback) + `COMMITMENT`(other, yes, no). "Get back to you" тодорхой алхам боловч хугацаа тодорхойгүй.
- **Татгалзал + өөр хувилбар** нэг мессежид → `REFUSAL` + `ALTERNATIVE`.
- **Давтан татгалзал:** мессеж бүрийг тусад нь шошголно. Өмнө нь хэлсэн татгалзлаа давтвал дахин `REFUSAL`.
- **Event тэмдэглэгээ** ("(Agent transfers the call to the supervisor)") нь мессежийн нэг хэсэг. Шилжүүлэлт харагдаж байвал `ESCALATION`(live).
- Hold-ыг энд шошголохгүй: `data/processed/events.csv`-д (notebook 02) аль хэдийн бий.

## 5. Жишээ (датанаас)

| Мессеж | Код |
|---|---|
| "I understand your frustration, but our return policy clearly states that we only accept returns within 30 days of purchase. However, I can assist you with troubleshooting the issue." | `EMPATHY`, `REFUSAL`(policy), `ALTERNATIVE` |
| "Thank you for holding. I have processed a refund for your order. You will receive a confirmation email shortly." | `ACTION_TAKEN`, `COMMITMENT`(unspecified, yes, no) |
| "I will escalate your concern to our refund department, and they will contact you within the next 24 hours." | `ESCALATION`(callback), `COMMITMENT`(other, yes, yes) |
| "I'm afraid we cannot waive the return fee as it's a standard charge for all returns. However, I can offer you a $10 discount on your next purchase as a gesture of goodwill." | `APOLOGY`, `REFUSAL`(policy), `EXPLANATION`, `ALTERNATIVE`, `COMPENSATION` |
| "I'm sorry to hear that. I'll do my best to assist you. Can you please provide me with your order number?" | `APOLOGY`, `COMMITMENT`(self, no, no) |
| "May I have your order number and email address?" | (код байхгүй) |

Сүүлийн өмнөх мөрийн "I'm afraid" нь харамсал илэрхийлж байгаа тул `APOLOGY` гэж үзсэн. Pilot-ийн дараа энэ дүрмийг шалгана.

## 6. Баталгаажуулах дараалал

1. **Pilot:** 10 conversation-ийг хоёр annotator бие даан шошголно. Код, шинж тус бүрээр Cohen's κ тооцно.
2. **Засвар:** κ < 0.60 код, шинжийн дүрмийг засна. Засаад ч бага бол нэгтгэх эсвэл хасна. Засварыг энэ файлд тэмдэглээд `v1`-ийг түгжинэ.
3. **Gold:** `eval_data_meta_v1.csv`-ийн 100 conversation (dev 40 / test 60), 10-ыг давхар шошголно.
4. **Загвар:** локал LLM-ийн prompt-ыг dev дээр сайжруулж, test дээр нэг удаа хэмжинэ.
5. **Шинжилгээнд оруулах босго:** annotator хоорондын κ ≥ 0.60 **ба** загварын test F1 ≥ 0.80 код, шинжийг л дүгнэлтэд ашиглана. Хангаагүйг notebook-т "найдваргүй" гэж тэмдэглээд дүгнэлтээс хасна.

## 7. Файл

- `agent_behavior_messages_v1.csv`: `conversation_id`, `message_id`, `codes` (`|`-ээр тусгаарласан, хоосон байж болно), `refusal_basis`, `commitment_actor`, `commitment_action`, `commitment_time`, `escalation_mode`, `note`
- Зөвхөн agent талын мессеж. `message_id` нь `data/processed/messages.csv`-тэй ижил.
- Хамааралгүй шинжийг хоосон үлдээнэ (жишээ нь `COMMITMENT` байхгүй бол `commitment_*` хоосон).
