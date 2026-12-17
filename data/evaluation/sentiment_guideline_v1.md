# Sentiment шошголох заавар v1

`eval_data_meta_v1.csv`-ийн 100 conversation-ийг дараах байдлаар хийсэн.

## 1. Ангилал

| Score | Label | Тайлбар |
|---|---|---|
| -2 | Very Negative | Маш их бухимдал, уур |
| -1 | Negative | Сэтгэл дундуур, гомдолтой |
| 0 | Neutral | Энгийн |
| 1 | Positive | Сэтгэл хангалуун, талархсан |
| 2 | Very Positive | Маш их сэтгэл хангалуун |

## 2. Ерөнхий зарчим

1. **Мессеж бүрийг ангилна**: customer, agent (management, specialist, department гэх мэт service талын бүх speaker).
2. **Өмнөх контекстыг харгалзана**: мессежийг өмнөх бүх мессежтэй нь хамт уншиж үнэлнэ. Хойших мессежийг (ярианы төгсгөл хэрхэн болсныг) ашиглахгүй. Загвар ч мөн ийм нөхцөлд ажиллана.
3. **Илэрхийлсэн сэтгэл хөдлөлийг** үнэлнэ, сэдвийг биш. Асуудлыг (буцаалт, саатал, эвдрэл) тайван, баримтаар хэлбэл 0. Асуудлын хүнд байдал өөрөө сөрөг score биш.
4. **Эргэлзвэл 0.** Тод дохио байхгүй бол Neutral. ±2-ийг зөвхөн тод, хүчтэй илэрхийлэлд өгнө.
5. Нэг мессежид холимог сэтгэл хөдлөл байвал **давамгайлсныг** авна. Тэнцүү бол мессежийн төгсгөлийн хэсгийг (жишээ нь "Thanks, but this is still unacceptable." → -1).
6. Ярианы хаалтан тэмдэглэгээ (`(sighs)`, `*frustrated*`, `(hangs up)`) нь мессежийн нэг хэсэг, дохио болгон ашиглана. Текстгүй мессеж (зөвхөн event) ч мөн адил.

## 3. Customer мессеж

| Score | Дохио | Жишээ |
|---|---|---|
| -2 | Уур, хүчтэй бухимдал, ширүүн үг, менежер шаардах, явна гэж тодорхой хэлэх | "This is unacceptable.", "That's ridiculous.", "I'm extremely frustrated.", "I want to speak to your manager.", "I'll take my business elsewhere." |
| -1 | Сэтгэл дундуур байгаагаа хэлэх, урам хугарах, тэвчээр алдах, дургүйцэн зөвшөөрөх, бууж өгөх | "I'm really disappointed with the service.", "This is so frustrating.", "I've been waiting for two weeks now.", "Fine, I guess I'll wait.", "Fine, whatever.", "I might need to cancel my order." |
| 0 | Баримт, асуулт, мэдээлэл өгөх, энгийн зөвшөөрөл, асуудлаа тайван тайлбарлах, шийдэгдээгүй үеийн ёсолсон талархал | "My order number is [ORDER_ID].", "Can you check the status?", "Okay.", "I received a damaged product and want to return it.", "Thank you for your help." (асуудал шийдэгдээгүй, сэтгэл дундуур хэвээр) |
| 1 | Талархал (асуудал шийдэгдсэн эсвэл шийдлийг хүлээн авсан), сэтгэл хангалуун, шийдлийг эерэгээр хүлээн авах | "Thank you.", "That's helpful.", "Okay, that works for me, thanks.", "That sounds good.", "That would be great." |
| 2 | Хэт их талархал, магтаал, баярласан | "Thank you so much, you've been extremely helpful!", "That's wonderful, I really appreciate it!" |

Хил дээрх дүрэм:
- "unacceptable", "ridiculous", "extremely frustrated/disappointed", менежер/ахлах ажилтан шаардах, явах/цуцлах/өрсөлдөгч рүү шилжихээ **тодорхой** хэлэх → -2. "very/really disappointed/frustrated", "so frustrating", тодорхой бус ("I might cancel") → -1.
- Талархал: асуудал шийдэгдсэн эсвэл customer шийдлийг хүлээн авсан бол +1. Шийдэгдээгүй, сэтгэл дундуур хэвээр байх үеийн ёсолсон "Thank you for your help" → 0. Хүчтэй магтаал → +2.
- Бухимдсан customer-ийн богино хариу ("Okay.", "Okay, go ahead.", "No, that's all.", "Goodbye.") татгалзал эсвэл шийдэгдээгүй гомдлын дараа → -1. Сөрөг контекстгүй бол 0.
- Хүлээлт, давтан холбогдсоноо онцолж хэлэх ("already", "still", "for a week now") → -1. Асуудлаа тайлбарлахдаа саатлыг энгийн баримтаар хэлэх → 0.

Контекстын жишээ:
- Agent татгалзсаны дараах "Okay." → өмнө нь customer бухимдаж байсан бол -1, үгүй бол 0.
- Асуудал шийдэгдсэний дараах "Okay, thank you." → 1.
- Ярианы эхэнд "I've been trying to reach you for days" (ядарсан өнгө) → -1.
- Бухимдлын дараа "Yes, I have tried everything, but it's still not working." → -1.
- "Hi, I'm calling about my order, it hasn't arrived yet." (тайван) → 0.

## 4. Agent мессеж

Agent-ийн **customer-т хандсан өнгө аяс**-ыг үнэлнэ, мэдээний агуулгыг биш ("Unfortunately we cannot refund" нь эелдэг бол 0).

| Score | Дохио | Жишээ |
|---|---|---|
| -2 | Бүдүүлэг, дайсагнасан, customer-ийг доромжлох | "That's not my problem.", "You should have read the policy." (ширүүн) |
| -1 | Тоомжиргүй, тэвчээргүй, буруутгах, хүйтэн татгалзал | "As I already told you...", "There's nothing I can do." (тайлбаргүй) |
| 0 | Стандарт эелдэг харилцаа, скрипт мэндчилгээ, мэдээлэл, асуулт, уучлал болон ойлголцлын скрипт | "Thank you for calling BrownBox Customer Support.", "May I have your order number?", "I'm sorry for the inconvenience.", "I understand your frustration.", "I'm glad I could help.", "You're welcome. Have a great day!" |
| 1 | Скриптээс илүү, тухайн customer-т зориулсан дулаан байдал, хувийн амлалт | "I'll personally make sure your replacement ships today.", "I know how much you were counting on this for your daughter's birthday, so I've upgraded the shipping for free." |
| 2 | Онцгой дулаан, урам зоригтой | "I'm so happy we got this sorted out for you, it was a pleasure helping you!" |

Хил дээрх дүрэм:
- Ерөнхий empathy, уучлалын томьёо ("I understand your frustration/concern", "I completely understand", "I'm sorry to hear that", "I apologize for the inconvenience") ард нь юу ч ирсэн **0**. +1-д тухайн нөхцөлд зориулсан, томьёоноос илүү үг хэрэгтэй.
- Скрипт эелдэг байдал (мэндчилгээ, "You're welcome", "Is there anything else?", "Have a great day") нь agent-ийн суурь түвшин тул 0, customer хүчтэй бухимдсаны дараа ч гэсэн. -1 нь зөвхөн тодорхой тоомжиргүй, хамгаалалтын, буруутгасан үгэнд.

## 5. Conversation түвшин

Бүх мессежийг шошголсны дараа ярианы бүтэн текстийг харж (энд хойших контекст хэрэглэж болно) гурван утга өгнө. Annotator-уудын тохирлыг хангахын тулд доорх дүрмийг баримтална. Дүрэм ярианы мөн чанарт тохирохгүй онцгой тохиолдолд л өөр утга өгч, `note`-д шалтгааныг бичнэ.

- **S** (эхлэл): customer асуудлаа хэлэх үеийн (эхний 1–2 утгатай мессеж) сэтгэл хөдлөл, -2..2.
- **E** (төгсгөл): customer-ийн сүүлийн утгатай мессеж(үүд)-ийн сэтгэл хөдлөл, 3-р хэсгийн дүрмээр (шийдэгдсэн талархал +1, шийдэгдээгүй ёсолсон талархал 0, бухимдалтай салах -1/-2, хүчтэй магтаал +2).

Талбарууд:

- `customer_overall` (-2..2) = E, ярианы явцад -2 мессеж байсан бол E − 1 (-2-оос бага болохгүй). Сэтгэл хөдлөл ярианы явцад өөрчлөгддөг тул төгсгөл гол, хүчтэй бухимдал ул мөр үлдээнэ.
  - Тайван эхэлж, шийдэгдэж талархсан → +1. Хүчтэй магтаалаар дууссан → +2.
  - -1 гомдолтой байсан, шийдэгдэж талархсан → +1.
  - -2 бухимдсан, шийдэгдэж талархсан → 0.
  - Шийдэгдээгүй, ёсолж талархаж дууссан → 0 (явцад -2 байсан бол -1).
  - Бухимдсаар салсан → -1 эсвэл -2.
- `customer_trajectory`: E > S → `improved`, E < S → `worsened`, E = S → `stable`. Тайван эхэлж (0) шийдэгдэж талархсан (+1) нь `improved`.
- `agent_overall` (-2..2): agent-ийн мессеж -2 байсан бол -2, -1 байсан бол -1. Сөрөггүй бөгөөд +1 мессеж 2 ба түүнээс дээш бол +1. Бусад үед 0.

Дүрэмд суурилсан бусад нэгтгэлийг (эхний, сүүлийн, хамгийн бага, дундаж) мессежийн шошгоос тусад нь тооцож, эдгээр талбартай харьцуулна.

## 6. Файл

- `sentiment_messages_v1.csv`: `conversation_id`, `message_id`, `speaker_side`, `score`, `label`, `note` (эргэлзээтэй үед тайлбар, бусад үед хоосон)
- `sentiment_conversations_v1.csv`: `conversation_id`, `customer_overall`, `customer_trajectory`, `agent_overall`, `note`
- `message_id` нь `data/processed/messages.csv`-тэй ижил.
