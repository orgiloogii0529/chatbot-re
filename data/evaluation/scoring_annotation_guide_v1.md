# Conversation scoring: хүний үнэлгээний заавар v1

Pilot-ийн 20 яриаг (`scoring_pilot_20.csv`) 6 хэмжээсээр гараар үнэлнэ. Үр дүн: `scoring_pilot_human.csv`.

## 0. Дараалал (anchoring bias-аас сэргийлэх)

1. Энэ зааврыг уншина. Ярианы текстийг **зөвхөн** `scoring_pilot_transcripts.md`-ээс уншина: LLM-ийн оролттой яг ижил текст (масктай, `[M###]` мессеж, `[E###]` event).
2. Үнэлж дуустлаа **дараах файлуудыг нээхгүй**: `scoring_pilot_20.csv` (resolution-ий LLM шошго, шалтгаан, sentiment), `outputs/scoring/`, `outputs/sentiment*/`, `outputs/topics/`. Тэдгээрт өөр загвар, өөр шатны дүгнэлт байгаа нь таны оноонд нөлөөлнө (anchoring).
3. Яриа бүрийг эхнээс нь дуустал уншаад, 6 хэмжээсийг тэр дор нь үнэлнэ. Оноо бүрт: нэг өгүүлбэр шалтгаан + нотолгооны ID (`M###`, `E###`, хэд хэдэн бол `;`-ээр).
4. Дууссаны дараа: 2-оос доошгүй хоногийн дараа `scoring_pilot_human_repeat.csv`-ийн 5 яриаг эхний оноогоо харалгүй дахин үнэлнэ (5-р хэсэг).

## 1. Шкал

DialEval-2 (NTCIR-16)-ийн DCH-2 корпустай ижил: хэмжээс бүр нэг **өгүүлбэр**, түүнтэй хэр санал нийлэхийг 5 түвшнээр.

| Оноо | Утга | DCH-2-ийн шкал |
|---|---|---|
| 5 | Бүрэн санал нийлнэ | 2 (strongly agree) |
| 4 | Ихэвчлэн санал нийлнэ | 1 |
| 3 | Аль нь ч биш / холимог | 0 |
| 2 | Ихэвчлэн санал нийлэхгүй | −1 |
| 1 | Огт санал нийлэхгүй | −2 (strongly disagree) |
| NULL | Ярианд үнэлэх үндэс байхгүй | (DCH-2-т байхгүй) |

**NULL** нь "мэдэхгүй, эргэлзэж байна" биш: ярианд тухайн хэмжээсийг дүгнэх ажиглалт огт байхгүй үед л (жишээ нь CS: customer төгсгөлд юу ч хэлээгүй, яриа тасарсан). Эргэлзвэл 3 биш, нотолгоонд хамгийн ойр оноог өгч, шалтгаандаа эргэлзээгээ бичнэ.

**"Agent" = компанийн тал бүхэлдээ**: primary agent, senior agent, department, supervisor бүгд. Шилжүүлгийн дараах ажилтны үйлдэл ч тооцогдоно.

## 2. Хэмжээсүүд

TA, DE, CS нь DCH-2-ийн A-, E-, S-score-ийн тодорхойлолт (Zeng et al., 2021). RQ, CU, EP нь DCH-2-т байхгүй: **санал болгосон тодорхойлолт, баталгаажуулах шаардлагатай.**

| Код | Нэр | Үнэлэх өгүүлбэр (энэ өгүүлбэртэй хэр санал нийлэх вэ) | Эх |
|---|---|---|---|
| TA | Task Accomplishment | The customer's problem has been solved by the end of this dialogue (to what extent?). | DCH-2 A-score |
| RQ | Response Quality | The agent's responses are correct, relevant and complete: they answer what was asked and give clear, actionable next steps. | санал |
| CU | Customer Understanding | The agent correctly understood the customer's problem and needs, asking for the right information without misreading or making the customer repeat themselves. | санал |
| DE | Dialogue Effectiveness | The customer and the agent interact effectively to solve the problem efficiently (no unnecessary turns, holds, transfers or repetition). | DCH-2 E-score |
| EP | Empathy & Politeness | The agent is polite and responds appropriately to the customer's feelings, beyond scripted phrases when the customer is upset. | санал |
| CS | Customer Satisfaction | The customer is satisfied at the end of this dialogue (with the dialogue, not with the product or the company). | DCH-2 S-score |

### Хил дээрх дүрэм

- **TA ба хүлээгдэж буй шийдэл.** Ярианы дотор шийдэгдсэн = 5. Тодорхой дараагийн алхам тохирсон (буцаалт эхэлсэн, X хоногт ирнэ, ticket нээсэн) = 4, хугацаа/хариуцагч тодорхойгүй бол 3. Татгалзсан, туслах боломжгүй, тодорхой алхамгүй = 1–2.
- **TA ба бодлогын хязгаар.** Компанийн бодлогоор боломжгүй хүсэлтийг үндэслэлтэй тайлбарлаж, өөр хувилбар санал болгосон бол TA бага (асуудал шийдэгдээгүй) байж болох ч RQ, EP өндөр байж болно. Хэмжээсүүдийг тусад нь үнэлнэ.
- **DE ба hold, transfer.** Hold, transfer өөрөө торгууль биш: асуудлыг шийдэхэд шаардлагатай байсан бол (мэргэжилтэнд шилжүүлэх) DE буурахгүй. Customer-ийг хэд хэдэн удаа хүлээлгэх, ижил мэдээллийг дахин асуух, буруу хэлтэс рүү шилжүүлэх нь DE-г бууруулна.
- **EP ба тайван customer.** Customer бухимдаагүй үед эелдэг, хэвийн яриа = 4–5. Бухимдсан customer-т зөвхөн "I understand your frustration" гэх загварын хэллэг давтаж, бодитоор хандаагүй бол 3 ба түүнээс доош.
- **CS-ийг TA-аас бүү хуулах.** Асуудал шийдэгдээгүй ч customer тайлбарыг хүлээн авч сэтгэл ханамжтай үлдэж болно, эсрэгээрээ ч. Customer-ийн төгсгөлийн үг, өнгө аясаас дүгнэнэ. Зөвхөн "Bye." гэвэл түүний өмнөх утгатай мессежийг харна.

## 3. Нотолгооны ID

- Оноо бүрт ядаж нэг ID. Хамгийн шийдвэрлэх мессеж/event-ийг (оноо яагаад ийм гэдгийг харуулах).
- Event-ийг (`E###`) DE-д ихэвчлэн ашиглана (hold, transfer).
- NULL бол ID хоосон, шалтгаандаа яагаад үндэс байхгүйг бичнэ.

## 4. Файлын бүтэц (`scoring_pilot_human.csv`)

| Багана | Агуулга |
|---|---|
| `conversation_id` | `C0013` гэх мэт (бөглөсөн) |
| `TA` … `CS` | 1–5 эсвэл `NULL` |
| `TA_reason` … `CS_reason` | нэг өгүүлбэр |
| `TA_ids` … `CS_ids` | `M004;M012` |
| `annotator` | таны нэр/код |
| `note` | ярианы талаарх бусад тэмдэглэл (rubric-д нэмэх санаа г.м.) |

## 5. Өөрийн тогтвортой байдал (intra-annotator)

DCH-2-т ч хүмүүсийн санал нийлэлт бага (Krippendorff α: A 0.30, E 0.32, S 0.21; 19–20 annotator). Нэг annotator-той үед хамгийн бага шалгалт нь өөрийнхөө тогтвортой байдал: `scoring_pilot_human_repeat.csv`-ийн 5 яриаг ≥ 2 хоногийн дараа эхний оноогоо харалгүй дахин үнэлнэ. Хэмжээс бүрийн зөрүү (±1 доторх хувь) нь дараагийн шатанд LLM-ээс хүлээх тохирлын дээд хязгаарыг заана: хүн өөртэйгөө 80% таарч байхад LLM-ээс 90%-ийг шаардах утгагүй.

## Эх сурвалж

- Zeng, Z., Kato, S., Sakai, T., Kang, I. (2021). *DCH-2: A Parallel Customer-Helpdesk Dialogue Corpus with Distributions of Annotators' Labels.* arXiv:2104.08755.
- NTCIR-16 Dialogue Evaluation Task (DialEval-2): https://dialeval-2.github.io/DCH-2/
