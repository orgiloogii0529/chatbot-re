# Evaluation data

Sentiment, topic шатны prompt, загварыг үнэлэх шошготой түүвэр.

| Файл | Агуулга |
|---|---|
| `eval_data_v1.csv` | Түүврийн 100 conversation-ийн 1896 мессеж (`text_masked`). `sentiment_messages_v1.csv`-тэй `conversation_id`, `message_id`-аар холбогдоно |
| `eval_data_meta_v1.csv` | 100 conversation, `split` (dev 40 / test 60), давхаргын proxy (`topic_cluster`, `neg_cue_bin`), `weight`. `notebooks/03_conversation_level_eda.ipynb`-ийн 5-р хэсэг хоёуланг нь үүсгэнэ |
| `sentiment_guideline_v1.md` | Sentiment шошголох заавар (-2..2 шкал, мессеж ба conversation түвшин) |
| `sentiment_messages_v1.csv` | 1896 мессеж бүрийн шошго (customer 869, agent 1027) |
| `sentiment_conversations_v1.csv` | 100 conversation: `customer_overall`, `customer_trajectory`, `agent_overall` |
| `sentiment_agreement_v1.csv` | Давхар шошголсон 10 conversation дээрх annotator хоорондын тохирол |

## Түүвэр

Stratified: сөрөг түлхүүр үгийн bin (`none` 40 / `low` 30 / `high` 30) × customer текстийн TF-IDF кластер (8). Сөрөг яриа санаатайгаар илүү авсан тул түүврийн ангиллын тархалт 997-гийнхоос өөр. 997-д дүгнэлт хийхэд `weight`-ээр жинлэнэ. Topic шат ижил 100 conversation-ийг ашиглана.

## Sentiment шошго хэрхэн үүссэн

**Шошгыг хүн биш, LLM (Claude Opus 5.5) хийсэн.** Prompt-ыг энэ шошготой харьцуулж үнэлэхэд гарах тоо нь хүний үнэлгээтэй биш, хүчтэй загварын шошготой хэр тохирч буйг хэмжинэ.

1. `sentiment_guideline_v1.md`-ийн эхний хувилбараар 5 annotator (тусдаа Claude agent) тус бүр 20 conversation-ийг мессеж бүрээр, зөвхөн өмнөх контекстыг харж гараар шошголсон. 10 conversation-ийг хоёр өөр annotator давхар шошголсон.
2. Annotator-ууд хил дээрх тохиолдлыг өөр өөрөөр шийдсэн. Үүнд agent-ийн empathy томьёо, шийдэгдээгүй үеийн талархал, trajectory, conversation-ийн нэгтгэл орсон. Эдгээрт дүрэм тогтоож guideline-д нэмсэн ("Хил дээрх дүрэм", 5-р хэсэг).
3. Annotator бүр багцаа шинэ дүрмээр дахин хянаж зассан. Gold = conversation-ийн үндсэн annotator-ийн шошго.

Давхар шошгоны тохирол (засварын өмнө → дараа):

| Талбар | n | Яг таарсан | ±1 дотор | κ (quadratic) |
|---|---|---|---|---|
| Customer мессеж | 80 | 98.8% → 93.8% | 100% | 0.99 → 0.95 |
| Agent мессеж | 102 | 97.1% → 100% | 100% | |
| `customer_overall` | 10 | 80% → 90% | 100% | 0.90 → 0.95 |
| `customer_trajectory` | 10 | 70% → 90% | | |

Давхар түүвэр жижиг (10 conversation) тул эдгээр тоо ойролцоо.

## Мэдэх ёстой зүйлс

- **Agent sentiment бараг тогтмол**: 1027 мессежийн 1016 нь 0, `agent_overall` 98 conversation-д 0. Accuracy-гаар үнэлэхэд ач холбогдолгүй тул ангилал тус бүрийн recall-ыг харна.
- **Customer-ийн -1 ба 0-ийн хил** хамгийн их зөрүүтэй: бухимдсан customer-ийн богино хариу ("Okay.", "Yes, please do that."), "already/still"-ийн онцлол. Багц 1 "богино хариу"-ны дүрмийг бусдаасаа өргөн хэрэглэсэн.
- **`customer_trajectory`** нь зөвхөн эхлэл ба төгсгөлийг харьцуулна, ярианы дундах оргилыг (жишээ нь 674: явцад -2 таван удаа) харахгүй. Оргилыг мессежийн хамгийн бага score, `customer_overall`-ийн -2 торгууль хэмжинэ.
- **E (төгсгөлийн төлөв)**: ёсолсон талархлын ард богино "No, that's all." ирэх үед annotator-ууд E-г өөр өөрөөр сонгосон (7, 521, 837). `note` баганад тайлбартай.
- Эргэлзээтэй 66 мессеж, 23 conversation-д `note` бий. Хүн хянахдаа эндээс эхэлнэ.
- **Test-ийг prompt сайжруулахад бүү ашигла.** Prompt-ыг dev дээр сайжруулж, test дээр эцэст нь нэг удаа хэмжинэ.
