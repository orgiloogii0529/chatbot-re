# Sentiment шошголох заавар — V2

**Хамрах хүрээ:** 100 customer-service conversation, 1,896 message. Customer 869; service тал (agent, specialist, supervisor гэх мэт) 1,027.

**Статус:** V1 шошгололтод хийсэн AI-assisted adjudication / хяналтын хувилбар. Энэ нь бие даасан хоёр дахь хүний annotation, эсвэл Local LLM-ийн туршилтын таамаглал биш. Даалгаврын зөвхөн local LLM ашиглах нөхцөлийг хангахын тулд энэ хувилбарыг reference draft гэж үзэж, шаардлагатай баталгаажуулалт, inference болон evaluation-ийг өөрийн локал орчинд хийнэ.

## 1. Үнэлэх ойлголт

Customer-ийн тухайн мессежээр **илэрхийлсэн сэтгэл хөдлөл, хандлага** (context-aware expressed sentiment)-ыг үнэлнэ. Agent-ийн хувьд хэрэглэгчид хандсан **харилцааны өнгө аяс**-ыг үнэлнэ. Эдгээр нь тусдаа хэмжигдэхүүн тул тэдгээрийн үр дүнг тус тусад нь тайлагнана.

Дараах ойлголтыг sentiment-тэй хольж болохгүй:
- асуудлын хүнд байдал;
- issue resolution буюу асуудал шийдэгдсэн эсэх;
- customer satisfaction буюу үйлчилгээний сэтгэл ханамж;
- cancellation / escalation / churn intent;
- өмнөх мессежийн сэтгэл хөдлөлөөс таамагласан боловч тухайн мессежид илэрхийлээгүй emotional state.

## 2. Ангилал

| Score | Label | Customer | Agent |
|---|---|---|---|
| -2 | Very Negative | Хүчтэй уур, ширүүн дургүйцэл, туйлын бухимдал | Илэрхий дайсагнал, доромжлол, бүдүүлэг хандлага |
| -1 | Negative | Дургүйцэл, санаа зовнил, урам хугаралт, бухимдал | Илэрхий тоомжиргүй, хамгаалсан, буруутгасан хандлага |
| 0 | Neutral | Баримт, асуулт, ердийн зөвшөөрөл, тодорхой sentiment байхгүй | Стандарт мэргэжлийн эелдэг харилцаа, баримт, асуулт, уучлал |
| 1 | Positive | Талархал, эерэг үнэлгээ, хөнгөрөл, эерэгээр хүлээн авах | Тухайн хэрэглэгчид чиглэсэн онцгой халамж, дулаан хандлага |
| 2 | Very Positive | Хүчтэй баяр, онцгой талархал, өндөр магтаал | Онцгой дулаан, урам зоригтой харилцаа |

## 3. Ерөнхий дүрэм

1. Мессежийн үндсэн нэгж нь conversation_id + message_id. Speaker_side-г эх өгөгдлөөс хадгална.
2. Target message болон түүнээс **өмнөх** мессежийг ашиглана. Ирээдүйн мессеж, conversation-ийн эцсийн үр дүн, label, note-г message inference-д оруулахгүй.
3. Өмнөх контекст нь ёжлол, далд утга, лавлагаа, давтан бүтэлгүйтлийг ойлгоход тусална. Өмнөх sentiment-ийг автоматаар өвлүүлэхгүй.
4. Асуудлыг баримтаар хэлэх нь Neutral. Илэрхий сэтгэл хөдлөл, үнэлгээ, дургүйцэл байвал чиглэл ба эрчмийг үнэлнэ.
5. Тодорхой бус бол 0. ±2 нь тод хүчтэй илэрхийлэл шаардана.
6. Холимог мессежид давамгайлсан илэрхийллийг авна; тэнцүү бол төгсгөлийн утгатай үнэлгээ давамгайлна. Хүчтэй үгийг дангаар нь механикаар хайхгүй; үгүйсгэл, ишлэл, ёжлол, speaker-ийг анхаарна.
7. Event нь speaker болон утга тодорхой үед нэмэлт нотолгоо. Hold, transfer, хугацаа, hang-up нь дангаараа sentiment биш. Speaker тодорхойгүй event-д customer/agent label хүчээр өгөхгүй; тусад нь event гэж хадгална. Одоогийн CSV-д event тусдаа багана байхгүй тул зөвхөн өгөгдсөн text_masked-г ашигласан.

## 4. Customer — хил зааг ба шийдвэрийн дараалал

| Текстийн нөхцөл | Score | Жишээ |
|---|---:|---|
| Асуудлыг тайван тайлбарлах | 0 | My order has not arrived yet. |
| Шууд үйлчилгээ хүсэх, цуцлах, шилжүүлэх | 0 | Can I speak to your manager? |
| Энгийн зөвшөөрөл, хүлээлт, салах ёс | 0 | Okay. / Sure, I'll hold. / Goodbye. |
| Хүчтэй бус боловч тод сөрөг үнэлгээ | -1 | I'm not satisfied with it. / That's disappointing. |
| Дургүйцэн зөвшөөрөх, бууж өгөх | -1 | Fine, whatever. / I guess that's better than nothing. |
| Хүчтэй, шууд уур бухимдал | -2 | This is unacceptable! / That's ridiculous! |
| Тодорхой эерэг үнэлгээ, хөнгөрөл | 1 | That's better. / That's good to know. / That sounds good. |
| Илэрхий талархал | 1 | Thank you for your help. |
| Хүчтэй баяр, магтаал | 2 | That's fantastic! / Thank you so much, you've gone above and beyond! |

### Хэрэглэх дараалал
- Үг нь мэдээлэл, энгийн хүсэлт, acknowledgment уу? Тийм бол 0, хэрэв тухайн хэллэг өөрөө дургүйцэл эсвэл эерэг үнэлгээ илэрхийлээгүй бол.
- Сөрөг/эерэг илэрхийлэл бий юу? Чиглэл, эрчмийг ангил.
- Мессеж холимог уу? Дээрх давамгайлах дүрмийг хэрэглэ.
- Эргэлзээтэй, зөвхөн өмнөх context сөрөг байсан бол 0; шаардлагатай бол note бич.

### Тусгай заалт
- "Okay.", "Yes, please do that.", "Sure, go ahead." нь өмнө нь бухимдалтай байсан ч дангаараа 0.
- "Okay, but please hurry." нь -1; "Fine, whatever." нь -1. Тухайн мессеж өөрөө тэвчээр алдсан/дургүйцсэн дохиотой.
- "I want to cancel my order" нь intent болохоос sentiment биш. "I'm not satisfied ... I want to cancel" нь -1; "This is ridiculous! I'm never ordering again" нь -2.
- "I am not satisfied" нь асуудлыг тайван тайлбарласан байсан ч шууд үнэлгээ тул -1.
- "still", "already", хугацаа дурдсан хэллэгийг автоматаар -1 болгохгүй. Давтан оролдлого/хүлээлтийг бухимдал эсвэл эсэргүүцэл илэрхийлэн онцолсон бол -1; энгийн статус бол 0.
- Илэрхий талархал ерөнхийдөө +1; шийдэгдээгүй асуудал байгаагаар нь 0 болгохгүй. Зөвхөн мэндчилгээ/салах ёсны хоосон хэллэг ("You too. Goodbye.") 0; "Thank you, bye" +1. "Thanks, but I'm still disappointed" -1; "Thanks, but this is unacceptable" -2.
- "Thank you so much" дангаараа +1; онцгой магтаалтай хавсарсан эрчимтэй талархал +2. "Very helpful" дангаараа заавал +2 биш.

## 5. Agent
- Стандарт greeting, scripted empathy, уучлал, мэдээлэл, courtesy closing: 0.
- Эелдэг татгалзал, журам тайлбарлах, муу мэдээ дамжуулах нь өөрөө сөрөг биш.
- Илэрхий dismissive, defensive, blaming wording ("if you insist" + өөрийгөө хамгаалах) нь -1; доромжлол -2.
- Тодорхой хэрэглэгчийн нөхцөлд тааруулсан онцгой дулаан үг, хувийн анхаарал, хувьчилсан амлалтыг +1 гэж үзнэ. Үйлчилгээний ердийн амлалт эсвэл scripted empathy дангаараа +1 биш. Онцгой хүчтэй дулаан, баяр +2.
- Уучлалын хэллэг эерэг/сөрөг утгыг хүчингүй болгохгүй; бүтэн мессежийг үнэлнэ.

## 6. Conversation-level label
Энд бүх conversation-ийг ашиглаж болно. Message-level inference-ийн ирээдүйн контекстийг хориглох дүрмээс ялгаатай.

### 6.1. Эхлэл S ба төгсгөл E
- S: customer асуудал/зорилгоо анх утгатай тайлбарласан мессежийн score. Хоосон мэндчилгээ, ерөнхий танилцуулга, ID өгөхөөс цааш тодорхой нөхцөл тайлбарласан эхний мессежийг сонгоно.
- E: customer-ийн сүүлийн утгатай байр суурь, үнэлгээ, эерэгээр хүлээн авах эсвэл дургүйцлээ илэрхийлсэн мессеж. Дан салах ёс, энгийн acknowledgment-ыг хасна. Өмнөх тодорхой байр суурийг өөрчлөөгүй цэвэр ёсолсон талархлыг энд төгсгөлийн байр сууриар сонгох албагүй (message-level +1 хэвээр).
- Сонгосон message ID-г initial_message_id, final_message_id баганад хадгална. E нь асуудал шийдэгдсэн гэсэн баталгаа биш.
- E > S: improved; E < S: worsened; бусад stable. Энэ нь илэрхийлсэн endpoint sentiment-ийн өөрчлөлт болохоос causal service effectiveness биш.

### 6.2. customer_overall — holistic label
Бүтэн ярианы эхлэл, гол сөрөг/эерэг илэрхийлэл, үргэлжилсэн хугацаа, эцсийн тодорхой байр суурь, сэргэлтийг авч үзнэ. Peak эсвэл E-ийн механик томьёо биш.
- -2: үргэлжилсэн эсвэл маш хүчтэй давамгай сөрөг хандлага, тод сэргэлтгүй.
- -1: давамгай сөрөг хандлага, энгийн талархал эсвэл зөвшөөрөл байсан ч тодорхой сөрөг үнэлгээ давамгай.
- 0: бодитоор төвийг сахисан эсвэл сөрөг ба эерэг илэрхийлэл тэнцвэржсэн.
- +1: эерэг үнэлгээ, талархал, сэргэлт давамгай.
- +2: хүчтэй эерэг баяр, талархал давамгай.
V1-ийн дүрэм болох max(-2, E - I(min_score == -2))-ийг customer_overall_rule нэрээр тусад нь хадгалсан. Энэ нь holistic label-ийн оронд ашиглахгүй.

### 6.3. agent_overall
Бүтэн харилцааны өнгө аясыг үнэлнэ. Стандарт мэргэжлийн харилцаа 0; тодорхой хувьчилсан халамж давамгай эсвэл онцгой дулаан байдал +1/+2; илэрхий тоомжиргүй/бүдүүлэг харилцаа давамгай -1/-2. Нэг сөрөг мессежийг автоматаар нийт үнэлгээ болгохгүй. Сөрөг agent мессежийн дохиог agent_negative_flag-д тусад нь хадгална.

### 6.4. Дүрэмд суурилсан үзүүлэлт
Count, mean, min, max, sentiment_delta, positive/negative ratio, shift count-ийг message score-оос тооцно. Shift count нь дараалсан customer score өөрчлөгдсөн тоо; agent turn-ийг тоолохгүй.

## 7. Файлын бүтэц
- sentiment_messages_v2.csv: conversation_id, message_id, speaker_side, score, label, note. V1-ээс өөрчилсөн мөрийн note-д шинэ шалгуурын код. Өөрчлөгдөөгүй V1 note нь түүхэн тайлбар бөгөөд V2 дүрэм давамгайлна.
- sentiment_conversations_v2.csv: customer_overall, customer_trajectory, agent_overall, note, S/E-ийн ID, score, aggregation болон label_source. V1 conversation файл байхгүй байсан тул шинээр хийсэн AI-assisted holistic review.
- sentiment_changes_v2.csv: оноо солигдсон мөр, old_score, new_score, text_masked, v1_note, reason. Эх файлыг засварлаагүй.
- sentiment_validation_v2.md: мөр/ID/ангиллын нийцэл ба тархалтын шалгалт.

## 8. Local LLM evaluation
1. Conversation ID-аар development/test split хийж, нэг яриа хоёр хэсэгт орохгүй байлга. Prompt-ийг development дээр сайжруулж test-ийг түгжинэ.
2. A: target message + speaker_side. B: preceding context + target message + speaker_side. Ижил model, prompt-ийн ангиллын шалгуур, generation parameters/JSON format. Context-ийн ялгааг л турш.
3. Target score, label, V1/V2 note, дараагийн мессеж, conversation-level label-ийг input-д өгөхгүй. Score -2..2; label score-той таарах ёстой.
4. Хариултын JSON-ийг validate хий. Parse error болон retry-г тэмдэглэ; invalid output-ийг Neutral гэж дүүргэхгүй.
5. Customer болон agent-ийг тус тусад нь Macro-F1, Accuracy, Quadratic Weighted Kappa, confusion matrix, class support/recall, inference time-аар харьцуул. Customer үндсэн; agent нь үйлчилгээний өнгө аясын тусдаа дүн. Very Positive цөөн тул хэлбэлзэл өндөр.
6. Conversation-ийн holistic label-ийг message label болон дүрэмд суурилсан aggregation-тай тусад нь харьцуул. Нэг annotator-ийн score өөрчлөлтийг inter-annotator agreement гэж нэрлэхгүй.
7. Reference хувилбарыг LLM-ээр өөрийг нь үнэлэхээс зайлсхий. AI-assisted label нь хүний бие даасан annotation биш. Боломжтой үед хяналтын subset-ийг хүн бие даан үнэлэх, эсвэл local-only нөхцөлд локал хяналтын хувилбар үүсгэх; provenance-ийг тайланд ил тод бич.

## 9. Судалгааны үндэслэл
- Song et al. (2019). Using Customer Service Dialogues for Satisfaction Analysis with Context-Assisted Multiple Instance Learning. https://aclanthology.org/D19-1019/ — customer utterance sentiment ба service satisfaction тусдаа шат.
- Labat et al. (2022). An Emotional Journey: Detecting Emotion Trajectories in Dutch Customer Service Dialogues. https://aclanthology.org/2022.wnut-1.12/ — context, trajectory-г isolated turn-тай харьцуулах.
- Labat et al. (2024). EmoTwiCS: a corpus for modelling emotion trajectories in Dutch customer service dialogues on Twitter. https://doi.org/10.1007/s10579-023-09700-0 — динамик сэтгэл хөдлөлийн үзүүлэлт.

Эдгээр судалгаа нь context болон trajectory ашиглах үндэслэл өгнө; V2-ийн 5 түвшин, хил зааг, endpoint болон holistic дүрмийн яг энэ хувилбар нь тухайн даалгаварт зориулсан зохиомж бөгөөд paper-оос шууд хуулсан арга биш.
