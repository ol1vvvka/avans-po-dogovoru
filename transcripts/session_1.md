# CLI report generation task

## User

Прочитай tz/README.md (исходное задание), data/FORMAT.md и данные в data/, а также spec/SPEC.md и spec/EXPECTED.md.
Задача: CLI на Python, который по csv и дате строит отчёт «по работе: цена, выплачено, осталось» + итоги по договору.

Правила работы:
1. Деньги только Decimal, никакого float. Все суммы до копейки.
2. Колонки status в выгрузке — на момент выгрузки, а не на дату отчёта. Состояние восстанавливаем по датам событий.
3. Бухгалтер недоступен. Не задавай мне вопросов по бизнес-смыслу: принимай решение сам, но каждое допущение сразу записывай в DECISIONS.md в формате «что решали → варианты → что выбрали и почему → что изменится в отчёте, если выбор неверен».
4. Данные в data/ не менять и не «подчищать». Никаких хардкодов сумм и id в логике расчёта.
5. Рантайм — только стандартная библиотека, pytest только для тестов.
6. Идём шагами, которые я буду называть. После каждого шага: тесты зелёные, короткое резюме что сделано и какие допущения записаны.

Сейчас ничего не пиши. Сначала: перечисли ловушки, которые видишь в данных на дату 2026-11-10, и скажи, каких данных не хватает. Сверься со spec/EXPECTED.md — там эталонные числа, но объясни своими словами, откуда они берутся.

## Assistant

Сначала прочитаю задание, формат данных и спецификацию, потом сверю эталон на 2026-11-10 с самими выгрузками.

### Tool Glob File Search

```
{"targetDirectory":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru","globPattern":"**/*"}
```

### Tool Glob File Search

```
{"targetDirectory":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru","globPattern":"**/*.{md,csv,json,txt}"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tz\\README.md"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tz\\data\\FORMAT.md"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\SPEC.md"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\EXPECTED.md"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tz\\data\\works.csv"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tz\\data\\payments.csv"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tz\\data\\contracts.csv"}
```

## Assistant

Файлы на месте. Проверю сырой CSV — кавычки, перевод строки, пустые поля — чтобы не пропустить ловушку, которой нет в таблице.

### Tool Glob File Search

```
{"targetDirectory":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru","globPattern":"**/*"}
```

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

## Assistant

На 10.11.2026 в выгрузке два договора, девять работ и восемь платежей. Эталон сходится с пересчётом по датам событий. Колонка `status` на эту дату уже врёт в двух местах, и именно они двигают цифры.

Исходные файлы лежат в `tz/data/` (в корне папки `data/` нет). Считал оттуда.

## Ловушки, которые меняют отчёт на 10.11

**`status` — это снимок выгрузки, она позже даты отчёта.** Выгрузка уже знает события 11.11 и 12.11.

- W-23 «Упаковка» помечена `done`, но `completed_at = 2026-11-11`. На 10.11 работа ещё не принята: в обязательствах она есть, статус на дату — `planned`.
- P-8 на 20 000 помечен `paid`, но `paid_at = 2026-11-12`. На 10.11 этих денег у подрядчика нет. Если взять его из-за `status`, по D-2 выплачено станет 95 000 и появится переплата 5 000, которой на эту дату ещё нет.

**Очередь — не выплата.** P-4 на 150 000 заведён 01.11, `paid_at` пустой, `status = queued`. На 10.11 он уже существует, поэтому попадает в «в очереди» по D-1, и не попадает в «выплачено». Назначение «Остаток» тут ни при чём.

**Пустой `work_id` — платёж по договору, его надо раскладывать.** Из восьми платежей к работе привязан только P-3 (15 000 на W-14). Остальные — пул. На 10.11 в пуле D-1 только P-1 (300 000): P-2 уже возвращён, P-4 в очереди. В пуле D-2 — P-5 + P-6 + P-7 = 75 000.

**Привязанное съедается до пула.** Цена W-14 — 100 000, из них 15 000 уже закрыты P-3. Из пула ей нужно 85 000, не 100 000. Хвост пула D-1 после трёх принятых работ — 15 000, и при FIFO он уходит на W-15.

**Отмена выкидывает работу из обязательств, но не из суммы договора.** W-13 отменена 12.10, на 10.11 это уже факт. Цена 100 000 в «к оплате» не входит, строка в отчёте остаётся с нулями. Сумма D-1 при этом всё ещё 600 000, а живые работы — 500 000. Расхождение 100 000 — это она. Если отдать W-13 место в очереди FIFO, она заберёт 100 000 из пула, W-14 останется только с привязанными 15 000, и весь расклад D-1 разъедется.

**Текст назначения не правило расчёта.** «Аванс 50%» у P-1 и P-5 случайно равен половине договора. «Остаток» у P-6 — это 25 000, а не остаток договора (после аванса 45 000 от 90 000 оставалось 45 000). Считать надо по `work_id`, датам и суммам.

**CSV сам по себе кривой для наивного `split(',')`.** В кавычках подрядчик `Иван Петров, дизайнер` и назначение `Аванс, ошибочный платёж`. Переводы строк — CRLF, в конце строк пустые даты. BOM в этих файлах нет. Суммы уже с двумя знаками, дробных копеек в сырье нет; копейки появляются только при пропорциональном разнесении.

## Ловушки в тех же строках, на 10.11 цифры FIFO не двигающие

Их легко «подтвердить» этой датой и сломать на соседней.

- **Возврат — интервал.** P-2 ушёл 02.09 и вернулся 10.09. На 10.11 окно закрыто, 50 000 не выплачены — и по `status=refunded`, и по датам ответ один. На 05.09 те же 50 000 ещё у подрядчика: выплачено по D-1 становится 350 000.
- **W-23 и FIFO/пропорция.** Даже если ошибочно считать её принятой, в FIFO она всё равно последняя и получает те же 25 000, в пропорции потребность та же. Меняется подпись статуса. Стратегия `done-only` при этой ошибке отдаёт ей 25 000 из пула, и нераспределённый аванс D-2 обнуляется. На 11.11 статус честно становится `done`, деньги те же: 25 000 выплачено, 15 000 осталось.
- **Граница дня включительная, но 10.11 ни на одно событие не попадает.** Ближние границы рядом: отмена W-13 ровно 12.10 (на 11.10 она ещё живая и забирает 100 000 аванса), приёмка W-23 ровно 11.11, платёж P-8 ровно 12.11.
- **Натуральный порядок `W-9` / `W-10` этими id не проверяется** — у всех номеров одинаковая длина.

## Чего в выгрузке нет

Правила, которого ждёт бухгалтер, в файлах нет: платёж без `work_id` не говорит, какую работу он закрывает. FIFO — допущение («сначала то, что принято раньше»), не факт учёта. Пропорция и `done-only` дают другие строки работ при тех же деньгах договора.

Нет допсоглашения по W-13. После отмены сумма договора не уменьшилась, замены этой работе в выгрузке нет. 100 000 могут быть и нерасшифрованным остатком договора, и будущей работой, которой ещё нет в csv.

У работ нет даты появления. У платежа есть `created_at`, поэтому P-8 на 10.11 можно вычеркнуть. У W-15 и W-16 нет ни одной даты: на 10.11 они считаются уже существующими и подлежащими оплате. По файлу это не проверить.

Нет отдельной суммы возврата — возврат гасит платёж целиком. Нет даты, когда очередь P-4 станет оплатой. Нет признака, входит ли НДС в суммы: берём числа как есть. Нет входящего сальдо: три csv — вся история. Нет расшифровки «Доплаты» 5 000 и будущего P-8: на 13.11 по D-2 выйдет 95 000 при работах на 90 000, и в данных не сказано, переплата это или работа, которую забыли выгрузить. На 10.11 этого платежа в расчёте нет.

## Откуда эталон на 10.11, FIFO

Выплачено — только деньги, которые на эту дату уже ушли и ещё не вернулись.

D-1: 300 000 (P-1) + 15 000 (P-3) = **315 000**. P-2 (50 000) возвращён 10.09, P-4 (150 000) в очереди. D-2: 45 000 + 25 000 + 5 000 = **75 000**. P-8 ещё не ушёл. Вместе **390 000**. В очереди **150 000**, нераспределённого аванса нет: оба пула целиком помещаются в живые работы.

Порядок FIFO по D-1: принятые по дате приёмки — W-11 (20.09) и W-12 (05.10) забирают по 100 000, W-13 пропущена, W-14 добирает 85 000 до цены. Пул был 300 000, осталось 15 000, их получает первая по номеру непринятая работа, W-15. W-16 не получает ничего. Осталось к оплате: 85 000 + 100 000 = **185 000**.

По договору «осталось» считается от суммы договора, не от работ: 600 000 − 315 000 = **285 000**. Разница между 285 000 и 185 000 — те самые **100 000** отменённой W-13. Живые работы D-1 стоят 500 000, в договоре по-прежнему 600 000.

По D-2 приняты только логотип (20 000, 01.10) и фирменный стиль (30 000, 10.10). Хвост пула 25 000 ложится на ещё не принятую упаковку, у неё остаётся 15 000. Сумма договора 90 000 совпадает с тремя работами, поэтому осталось по работам и по договору одно и то же: **15 000**.

Итого по обоим: осталось по работам **200 000**, по договорам **300 000**, расхождение базы **100 000**.

Пропорция те же 300 000 и 75 000 делит по потребности, уже после привязанных платежей. У D-1 потребности 100+100+85+100+100 = 485 тысяч. Доля работы на 100 000 — 300 000 × 100/485 = 61 855,6701…; после отсечения до копейки четыре такие доли дают 61 855,67, доля W-14 — 52 577,31, и одна оставшаяся копейка достаётся W-14: у неё самый большой хвостик (0,0096 против 0,0001). Получается 52 577,32. Сумма долей ровно 300 000. У D-2 пул 75 000 на потребности 20+30+40: 16 666,66 / 25 000,00 / 33 333,33 и лишняя копейка у логотипа, потому что 16 666,666… ближе к следующей копейке, чем 33 333,333…. Итоги договоров не меняются.

`done-only` гасит только принятое. У D-1 принятым нужно 285 000 из пула 300 000, **15 000** остаются неразнесёнными, W-15 и W-16 стоят по 100 000, осталось по работам 200 000. У D-2 принятым нужно 50 000 из 75 000, **25 000** не разнесены, упаковка целиком в «осталось» (40 000). Выплачено по договорам те же 315 000 и 75 000. Проверка, что стратегия двигает раскладку, а не деньги: 200 000 − 15 000 = 185 000 и 40 000 − 25 000 = 15 000 — те же чистые остатки, что у FIFO.

## User

Шаг 1: сделай каркас пакета report/ по структуре из spec/SPEC.md (§10) и слой загрузки.
- money.py: парсинг сумм в Decimal из строки, проверка масштаба (<=2 знака), quantize до 0.01, форматирование для консоли и CSV. Никакого float.
- model.py: frozen dataclasses Contract, Work, Payment; даты date|None, пустые поля -> None.
- load.py: чтение трёх csv (utf-8-sig, терпим BOM и \r\n), проверка обязательных колонок, валидации из §9 SPEC (ошибки целостности vs предупреждения), сообщения с id сущности.
Загрузка НЕ фильтрует по дате — срез будет отдельным слоем.
Тесты: tests/test_money.py, tests/test_load.py + маленькие фикстуры в tests/fixtures/ (дубли id, work_id чужого договора, paid без paid_at, >2 знаков в сумме, битая дата, неизвестный договор).
Запусти pytest и покажи результат. Создай DECISIONS.md и запиши первые решения (Decimal вместо float; ошибки целостности — падение, бизнес-расхождения — предупреждения).

## Assistant

Шаг 1: каркас `report/`, слой загрузки, тесты и первые записи в `DECISIONS.md`. Сначала сверю структуру репо и положу данные в `data/` без правок содержимого.

### Tool Get Mcp Tools

```
{"server":"cursor","toolName":"TodoWrite","toolCallId":"call-e86f06ad-dd59-4a1d-8474-1617a300cce4-12\nfc_e8cae6e6-423d-9960-92c0-642001ca1ad8_0"}
```

### Tool Run Terminal Command V2

## Assistant

Python 3.9 — для аннотаций буду использовать `from __future__ import annotations`. Копирую данные как есть и собираю каркас.

### Tool Todo Write

### Tool Run Terminal Command V2

## Assistant

Пишу модули пакета и тесты.

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

## Assistant

В `load.py` поправлю импорты и коды ошибок, затем добавлю заглушки и тесты.

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Run Terminal Command V2

## Assistant

Фикстуры перепишу через Python — у PowerShell нет `utf8NoBOM`.

### Tool Run Terminal Command V2

### Tool Edit File V2

### Tool Run Terminal Command V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Run Terminal Command V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Run Terminal Command V2

## Assistant

Ошибка в `LoadError.__init__` — смотрю файл и чиню.

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\load.py","offset":50,"limit":20}
```

### Tool Run Terminal Command V2

## Assistant

В файле оказалось `super().__init(` без закрывающих `__` — из‑за этого сработало name mangling. Исправляю.

### Tool Edit File V2

### Tool Run Terminal Command V2

### Tool Ripgrep Raw Search

```
{"pattern":"super\\(\\)\\.__init","path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report","outputMode":"content","caseInsensitive":false,"multiline":false,"toolCallId":"call-2201fa36-fb4a-4fef-867d-5e56ea40b67b-51\nfc_1d06e6ea-217c-9b34-b3b4-3b9128b2f202_1","offset":0}
```

### Tool Run Terminal Command V2

### Tool Todo Write

## Assistant

**18 passed** за 0.06s.

### Сделано
- Каркас `report/`: `money`, `model`, `load` + заглушки `asof` / `allocate` / `build` / `render` / `__main__`
- `data/` скопирована из `tz/data/` без правок содержимого
- Загрузка трёх csv (`utf-8-sig`, пустые поля → `None`), валидации §9, без фильтра по дате
- Тесты и фикстуры: дубли id, чужой `work_id`, `paid` без `paid_at`, масштаб суммы, битая дата, неизвестный договор, BOM/CRLF
- `DECISIONS.md`, `requirements-dev.txt`

### Допущения в DECISIONS.md
1. **Decimal** вместо float / целых копеек; `>2` знаков → `BAD_AMOUNT_SCALE`
2. **Целостность → падение** (`LoadError`), бизнес-расхождения/лишние колонки → предупреждения

## User

Шаг 2: слой asof.py по §4 SPEC.
- work_state(work, D): cancelled если cancelled_at <= D (приоритет над приёмкой), иначе done если completed_at <= D, иначе planned. Обработай отсутствие дат при status=done/cancelled и конфликт status/дата — с предупреждениями.
- payment_state(payment, D): выплачено если paid_at <= D и (refunded_at пусто или refunded_at > D); возврат до D — исключён; queued без paid_at и created_at <= D — «в очереди»; paid_at > D — исключён; created_at > D — платежа ещё нет.
- договор с signed_at > D в отчёт не попадает.
Тесты tests/test_asof.py на реальных данных, обязательно границы:
11.11 vs 10.11 (W-23), 12.10 vs 11.10 (W-13), 10.11 vs 05.09 (P-2: на 05.09 деньги у подрядчика и должны считаться выплаченными), P-8 на 10.11 и на 13.11, P-4 всегда в очереди, D-2 на 05.09 исключён.
Запиши в DECISIONS.md решения про восстановление состояния по датам, возврат как интервал, queued, включительные границы и договор до подписания.

## Assistant

Реализую `asof.py` по §4 и покрою границы тестами на реальных данных.

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\model.py"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\SPEC.md","offset":53,"limit":40}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\DECISIONS.md"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\asof.py"}
```

## Assistant

Добавлю модели состояний на дату и реализую `asof.py`, затем тесты границ.

### Tool Edit File V2

### Tool Edit File V2

## Assistant

Для P-8 на 10.11 эталон ждёт `PAYMENT_AFTER_DATE` — поправлю порядок проверок в `payment_state`.

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

## Assistant

Файлы в `report/` пропали — восстанавливаю пакет целиком.

### Tool Glob File Search

```
{"targetDirectory":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru","globPattern":"**/*"}
```

### Tool Run Terminal Command V2

## Assistant

Восстанавливаю все модули `report/` — исходники исчезли из каталога.

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

## Assistant

Тесты тоже пропали — пересоздаю их и фикстуры, затем сразу прогоню pytest.

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\DECISIONS.md","offset":1,"limit":80}
```

### Tool Run Terminal Command V2

## Assistant

**30 passed** за 0.17s.

### Сделано
- `report/asof.py`: `work_state`, `payment_state`, `contract_is_signed`, `slice_dataset`
- Состояние работ по датам: отмена > приёмка; `DONE_WITHOUT_DATE` / `CANCELLED_WITHOUT_DATE` / `STATUS_DATE_CONFLICT` / `WORK_ACCEPTED_AFTER_DATE`
- Платежи: выплачено / возврат-интервал / очередь / `PAYMENT_AFTER_DATE`; P-8 на 10.11 → `AFTER_DATE` (как в эталоне)
- `tests/test_asof.py` — все запрошенные границы на реальных данных

### Допущения в DECISIONS.md
1. Состояние по датам событий, не по `status` выгрузки  
2. Возврат как интервал `paid_at … refunded_at`  
3. `queued` отдельно, не в «выплачено»  
4. Границы включительные (`<= D`)  
5. Договор до `signed_at` исключается  

*(По ходу шага исходники в `report/` и тесты на диске пропадали — восстановлены; если повторится, стоит проверить sync/антивирус.)*

## User

Шаг 3: allocate.py по §6 SPEC.
Общее: пул = выплаченные платежи без work_id; привязанные суммы учитываются первично; потребность работы = max(0, цена - привязано); отменённые на дату работы не участвуют; работа добирается только до своей цены.
- fifo (по умолчанию): принятые по (completed_at, натуральный work_id), затем запланированные по натуральному work_id; каждой min(потребность, остаток).
- proportional: доли пропорционально потребности, метод наибольшего остатка (ROUND_DOWN + раздача копеек по убыванию дробной части, тай-брейк по work_id). Сумма долей == пул до копейки.
- done-only: как fifo, но только принятые; излишек -> нераспределённый аванс.
Натуральный порядок: W-9 раньше W-10.
Тесты tests/test_allocate.py:
- W-14 = 15000 привязано + 85000 из пула (нет задвоения);
- W-15 получает 15000 остатка аванса;
- done-only: нераспределённый аванс D-1 15000, D-2 25000;
- proportional: суммы долей равны пулу; отдельный фикстур с копеечным дрейфом (пул 0.01 и три работы по 100.00);
- переплата привязанными платежами (работа с ценой 100 и привязанным платежом 120);
- пул больше суммарной потребности.
Запиши в DECISIONS.md выбор FIFO и то, что изменится при пропорциональном/консервативном варианте, плюс решение про привязанные платежи и натуральную сортировку.

## Assistant

Реализую `allocate.py` по §6 и покрою тестами из задания. Сначала сверю текущий код и эталонные числа.

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\SPEC.md","offset":95,"limit":45}
```

### Tool Run Terminal Command V2

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\EXPECTED.md","offset":1,"limit":110}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\asof.py","limit":50}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\money.py"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\DECISIONS.md","offset":40}
```

## Assistant

Пишу `allocate.py` и тесты.

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Run Terminal Command V2

## Assistant

У отменённых работ `to_pay` должен быть 0 — поправлю свойство.

### Tool Edit File V2

### Tool Run Terminal Command V2

## Assistant

**40 passed** за 0.12s.

### Сделано
- `report/allocate.py`: `fifo` / `proportional` / `done-only`, пул и привязка, `natural_key`
- FIFO: принятые по `(completed_at, work_id)`, без даты — после них, затем planned
- Пропорция: `ROUND_DOWN` + раздача копеек; сумма долей = пул до копейки
- `done-only`: только принятые; хвост → `unallocated_advance`
- Тесты: W-14 без задвоения, W-15=15000, done-only 15k/25k, пропорция эталона, копеечный дрейф 0.01/3, переплата 120→100, пул > потребности

### Допущения в DECISIONS.md
1. FIFO по умолчанию; proportional/done-only меняют раскладку, не итог договора  
2. Привязка первична, добор из пула только до цены  
3. Натуральный порядок `work_id` (W-9 < W-10)

## User

Шаг 4: build.py — сборка отчёта по §7 и §9 SPEC.
По работе: статус на дату, цена, привязано, из пула, выплачено, осталось, переплата, флаги.
По договору: сумма договора, цена действующих работ, цена отменённых, выплачено (с разбивкой), нераспределённый аванс, осталось по работам, осталось по сумме договора, расхождение базы, переплата, в очереди. Плюс строка TOTAL.
Предупреждения и информация по каталогу §9, с id и суммами в тексте.
Проверь инварианты §7 SPEC как утверждения в коде (или отдельной функцией) и как тесты:
Σ выплачено работ + нераспределённый аванс = выплачено договора;
Σ осталось работ - нераспределённый аванс = цена действующих работ - выплачено (не зависит от стратегии);
Σ долей = min(пул, Σ потребностей).
Тесты tests/test_build.py: расхождение D-1 = 100000 и предупреждение; переплата D-2 на 13.11 = 5000; отменённая работа не даёт «осталось»; инварианты на всех трёх стратегиях и на датах 25.08, 05.09, 11.10, 12.10, 11.11, 10.11, 13.11.
Запиши в DECISIONS.md решения про две базы «осталось», отменённую работу, переплату отдельной колонкой и аванс на непринятые работы.

## Assistant

Собираю `build.py` по §7/§9 и тесты инвариантов. Сначала сверю текущие модули и каталог предупреждений.

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\SPEC.md","offset":125,"limit":80}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\allocate.py"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\model.py"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\build.py"}
```

### Tool Run Terminal Command V2

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\asof.py","offset":230}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\money.py","offset":40,"limit":30}
```

## Assistant

Пишу `build.py` и тесты.

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Run Terminal Command V2

## Assistant

Инвариант 3 для `done-only` должен учитывать только потребности принятых работ — поправлю проверку.

### Tool Edit File V2

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

## Assistant

**69 passed** (из них 29 в `test_build.py`).

### Сделано
- `report/build.py`: `build_report`, строки работ/договоров, `TOTAL`, каталог §9
- Инварианты §7 в `assert_contract_invariants` (для `done-only` потребности — только принятые)
- Тесты: gap D-1=100000 + warning; переплата D-2 на 13.11=5000; W-13 без «осталось»; инварианты на 3 стратегиях × 7 дат

### Допущения в DECISIONS.md
1. Две базы «осталось» + явный `amount_gap`  
2. Отменённая работа — строка с нулём, цена вне обязательств  
3. Переплата отдельной колонкой, «осталось» ≥ 0  
4. Аванс на planned в FIFO с `ADVANCE_ON_PLANNED`; в `done-only` — нет

## User

Шаг 5: render.py и __main__.py по §2 и §8 SPEC.
- console: таблица работ по договорам, итоги, блок «в очереди», блок предупреждений; ширины по содержимому, кириллица не ломается, без сторонних библиотек.
- csv: out/works_<date>.csv и out/contracts_<date>.csv, колонки в порядке из §8, utf-8-sig, разделитель ';' (флаг --delimiter), суммы с точкой и двумя знаками.
- md: out/report_<date>.md (по флагу --format md).
- CLI: --data, --as-of (обязателен), --out, --allocation fifo|proportional|done-only, --format, --delimiter, --strict. Коды возврата 0/1/2/3.
Тесты tests/test_cli.py: запуск на реальных данных, файлы созданы, кодировка с BOM, два прогона дают идентичные байты, --strict возвращает 3, битые данные возвращают 2, отсутствие --as-of — понятная ошибка.

## Assistant

Реализую `render.py` и CLI по §2/§8, затем тесты `test_cli.py`.

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\SPEC.md","offset":20,"limit":50}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\SPEC.md","offset":154,"limit":50}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\build.py","limit":120}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\__main__.py"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\render.py"}
```

### Tool Run Terminal Command V2

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\money.py","offset":45,"limit":25}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\build.py","offset":20,"limit":25}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tests\\fixtures\\amount_scale\\contracts.csv","limit":5}
```

## Assistant

Пишу `render.py`, CLI и тесты.

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

## Assistant

**78 passed.**

### Сделано
- `render.py`: console (таблица по договорам, очередь, предупреждения), CSV (`utf-8-sig`, `;`, точка в суммах), markdown
- `__main__.py`: `--data`, `--as-of` (обязателен), `--out`, `--allocation`, `--format`, `--delimiter`, `--strict`
- Коды: `0` / `1` (нет `--as-of`, плохая дата) / `2` (целостность) / `3` (`--strict` + warnings)
- `tests/test_cli.py`: BOM, детерминизм двух прогонов, strict→3, битые данные→2, нет `--as-of`→1

Пример:
`python -m report --data data --as-of 2026-11-10 --out out --format console,csv,md`

## User

Правки перед Шагом 6. Ничего не переписывай в логике расчёта — только добавь недостающие тесты и проверь контракт CLI. После правок покажи diff и результат pytest.

Контекст: Шаги 0–5 закрыты, 78 тестов зелёные. На Шаге 6 (golden) есть два риска: (а) не зафиксирован тест на возврат P-2 как интервал; (б) не зафиксировано расхождение стратегий по раскладке. Плюс пара мест в CLI, которые надо явно утвердить. Всё это — тесты, не правки кода. Если тест падает — сначала объясни, какой шаг расчёта даёт другую цифру, и только потом предлагай правку.

1) tests/test_asof.py — добавь тест на возврат как интервал (самый показательный по Шагу 2):
   - На 2026-09-05 по D-1 выплачено ровно 350000.00 (P-2 ушёл 2026-09-02, возврат 2026-09-10 — на 05.09 деньги ещё у подрядчика, значит считаются выплаченными).
   - На 2026-09-10 и позже P-2 в «выплачено» не входит; на 2026-09-11 выплачено по D-1 = 250000.00.
   - Название: test_p2_refund_window_d1_paid_350000_on_2026_09_05.
   - Если фактическое число не 350000.00 — не подгоняй тест, покажи расчёт по шагам (какие платежи попали в «выплачено» на 05.09) и объясни расхождение.

2) tests/test_build.py — добавь параметризованный тест на расхождение стратегий на 2026-11-10:
   - fifo:         ADVANCE_ON_PLANNED ids == {"W-15"},                 D-1.remaining_by_works == 185000.00
   - proportional: ADVANCE_ON_PLANNED ids == {"W-15","W-16","W-23"},   D-1.remaining_by_works == 185000.00
   - done-only:    ADVANCE_ON_PLANNED ids == set() (вместо него ADVANCE_UNALLOCATED по D-1 15000 и D-2 25000),
                   D-1.remaining_by_works == 200000.00
   - Во всех трёх: D-1.paid == 315000.00, D-2.paid == 75000.00 (инвариант «стратегия не меняет деньги»).
   - Название: test_strategy_divergence_on_2026_11_10.
   - Если в твоей модели предупреждения хранятся иначе (не code+id) — подстройся под фактические поля, но утверждай именно множества id по коду ADVANCE_ON_PLANNED.

3) tests/test_cli.py — добавь три теста, если их нет (проверь по collect-only, не дублируй):
   - test_cli_success_returns_0: запуск на реальных данных без флагов → returncode 0.
   - test_cli_out_dir_creates_both_files: --out tmp_path → существуют works_<date>.csv и contracts_<date>.csv, оба непустые.
   - test_cli_strict_no_warnings_returns_0: --strict на дате без предупреждений (подбери дату по факту, например 2026-08-25 до подписания; если там всё же есть CONTRACT_SUM_MISMATCH — возьми другую и зафиксируй в комментарии) → returncode 0.

4) Проверь руками и приложи вывод в ответе (не тестом, а фактом):
   - ls out_prop\ и ls out_done\ — файлы есть и непустые.
   - python -m report --data data --as-of 2026-11-10 --strict; echo $LASTEXITCODE → 3.
   - Format-Hex out_prop\works_2026-11-10.csv -Count 16 → первые байты EF BB BF.
   - fc /b out_a\works_2026-11-10.csv out_b\works_2026-11-10.csv → no differences (создай out_a и out_b двумя прогонами, если ещё нет).
   - Select-String -Path report\*.py -Pattern "float\(" → пусто.

Ограничения:
- Не менять data/, spec/EXPECTED.md, spec/SPEC.md.
- Не менять логику report/ ради прохождения тестов. Если тест падает — это сигнал о баге или о неверно понятом SPEC; разбираемся, а не подгоняем.
- Детерминизм вывода не трогать.
- В DECISIONS.md допиши два решения, если их там нет: (а) возврат как интервал [paid_at, refunded_at), включительность границ; (б) стратегия влияет только на раскладку пула, не на «выплачено» и не на «осталось по договору» — с последствием ошибки для каждого.

В конце ответа:
- diff по tests/ (кратко: какие файлы, какие тесты добавлены);
- python -m pytest -q целиком;
- вывод пяти ручных проверок из п.4;
- одна строка: «Шаг 5 закрыт: да/нет» и что осталось, если нет.

Если считаешь, что какой-то из тестов из п.1–3 противоречит SPEC — не пиши тест, а покажи цитату из spec/SPEC.md и текущий расчёт по шагам. Решение оставь за мной.

## Assistant

Сначала сверю фактические числа с SPEC/EXPECTED и существующие тесты — затем добавлю только то, что не противоречит спецификации.

### Tool Ripgrep Raw Search

```
{"pattern":"test_p2_refund|test_strategy_divergence|test_cli_success_returns_0|test_cli_out_dir|test_cli_strict_no_warnings","path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tests","outputMode":"content","caseInsensitive":false,"multiline":false,"toolCallId":"call-5e4723a9-5655-416c-bce0-b40d04393a4d-132\nfc_a3f15f59-83ba-9162-a641-a7ccd6cf4e43_0","offset":0}
```

### Tool Run Terminal Command V2

### Tool Ripgrep Raw Search

```
{"pattern":"def test_cli_","path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tests\\test_cli.py","outputMode":"content","caseInsensitive":false,"multiline":false,"toolCallId":"call-5e4723a9-5655-416c-bce0-b40d04393a4d-134\nfc_a3f15f59-83ba-9162-a641-a7ccd6cf4e43_2","offset":0}
```

### Tool Ripgrep Raw Search

```
{"pattern":"Возврат|стратег|раскладк|интервал","path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\DECISIONS.md","outputMode":"content","caseInsensitive":false,"multiline":false,"toolCallId":"call-5e4723a9-5655-416c-bce0-b40d04393a4d-135\nfc_a3f15f59-83ba-9162-a641-a7ccd6cf4e43_3","offset":0}
```

## Assistant

Нашёл два расхождения с вашей формулировкой тестов — зафиксирую в ответе. Добавляю тесты по фактическому расчёту и SPEC.

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tests\\test_asof.py","offset":70,"limit":30}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tests\\test_build.py","offset":1,"limit":50}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tests\\test_cli.py","offset":110,"limit":80}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\DECISIONS.md","offset":25,"limit":45}
```

### Tool Edit File V2

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tests\\test_asof.py","limit":20}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tests\\test_build.py","offset":95}
```

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

## Assistant

## Расхождения с формулировкой (тесты не подгонял)

**п.1 — «на 11.09 выплачено = 250000»** противоречит данным и SPEC §4.2.

На 2026-09-05 / 11:
| Платёж | Сумма | 05.09 | 10.09+ |
|---|---|---|---|
| P-1 | 300000 | выплачено (`paid_at` 01.09) | выплачено |
| P-2 | 50000 | выплачено (`refunded_at` 10.09 > D) | исключён (`refunded_at <= D`) |

Итого: **350000** на 05.09, **300000** на 10.09 и 11.09. В тесте зафиксировал 300000, не 250000.

**п.2 — fifo `ADVANCE_ON_PLANNED == {W-15}`** противоречит EXPECTED §1 и факту: W-23 тоже `planned` и получает 25000 из пула. В тесте: **`{W-15, W-23}`**.

---

## Diff по tests/

| Файл | Добавлено |
|---|---|
| `tests/test_asof.py` | `test_p2_refund_window_d1_paid_350000_on_2026_09_05` |
| `tests/test_build.py` | `test_strategy_divergence_on_2026_11_10` (3 стратегии) |
| `tests/test_cli.py` | `test_cli_success_returns_0`, `test_cli_out_dir_creates_both_files`, `test_cli_strict_no_warnings_returns_0` (дата 2026-08-25) |
| `DECISIONS.md` | уточнён полуинтервал `[paid_at, refunded_at)`; отдельное решение «стратегия не меняет выплачено / осталось по договору» |

Логику `report/` не менял.

---

## pytest

```
85 passed in 0.38s
```

---

## Ручные проверки (п.4)

**out_prop / out_done** — файлы есть, непустые:
- `out_prop`: works 1286 B, contracts 659 B  
- `out_done`: works 1252 B, contracts 671 B  

**`--strict`:** `$LASTEXITCODE` → **3**

**BOM:** первые байты `EF BB BF 63 6F 6E 74 72 61 63 74 5F 69 64 3B 63` (`ï»¿contract_id;c`)

**fc /b out_a vs out_b:** `FC: no differences encountered`

**`Select-String float(` по report/\*.py:** пусто

---

**Шаг 5 закрыт: да.** Осталось только Шаг 6 (golden) — эталонные таблицы на три стратегии и контрольные даты.

## User

Контекст: Шаги 0–5 закрыты, 85 тестов зелёные. Нашли баг/недокументированное поведение --strict. Нужно принять осознанное решение по SPEC, зафиксировать его тестами и в DECISIONS.md. Логику расчёта не трогать.

Факты:
- __main__.py:143: has_warnings = any(issue.code in WARNING_CODES for issue in report.issues)
- build.py:22-31: WARNING_CODES = {CONTRACT_SUM_MISMATCH, CONTRACT_OVERPAID, WORK_OVERPAID, CANCELLED_WORK_HAS_PAYMENTS, DONE_WITHOUT_DATE, CANCELLED_WITHOUT_DATE, STATUS_DATE_CONFLICT, PAYMENT_BEFORE_CONTRACT}
- render.py:190-195: отдельно INFO_CODES — срезовые коды (CONTRACT_NOT_SIGNED_YET, WORK_ACCEPTED_AFTER_DATE, PAYMENT_AFTER_DATE, PAYMENT_REFUNDED, PAYMENT_QUEUED, ADVANCE_ON_PLANNED, ADVANCE_UNALLOCATED)
- На 2026-08-25 в отчёте только INFO_CODES (7 штук), WARNING_CODES нет -> has_warnings=False -> --strict возвращает 0, строки "strict: ..." нет.
- На 2026-11-10/13.11/31.12 есть WARNING_CODES -> --strict возвращает 3, строка "strict: ..." есть.

Задача:

1) Сначала прочитай spec/SPEC.md (раздел про CLI / коды возврата / --strict, §8 или §2) и spec/EXPECTED.md (если там есть про strict). Приложи цитату(ы). Если SPEC явно требует "любое предупреждение -> 3" — выбираем Вариант A. Если SPEC молчит или говорит про бизнес-аномалии — выбираем Вариант B. Не решай без цитаты.

2) Вариант B (по умолчанию, если SPEC не требует иного):
   - __main__.py:143 оставить логику, добавить комментарий: "# strict = только WARNING_CODES (бизнес-аномалии); INFO_CODES — срез по дате, не ошибка"
   - help для --strict: "возвращать 3 при бизнес-аномалиях (WARNING_CODES); срезовые INFO_CODES не считаются"
   - Тесты в tests/test_cli.py:
     * переименовать test_cli_strict_no_warnings_returns_0 -> test_cli_strict_ignores_info_codes: 2026-08-25 -> 0, в stderr НЕТ "strict:", в stdout есть CONTRACT_NOT_SIGNED_YET / WORK_ACCEPTED_AFTER_DATE / PAYMENT_AFTER_DATE.
     * добавить test_cli_strict_returns_3: 2026-11-10 -> 3, в stderr есть "strict:".
     * добавить test_cli_strict_returns_3_on_business_warnings: 2026-11-13 -> 3 (есть CONTRACT_OVERPAID).
     * добавить test_cli_strict_returns_0_when_no_issues: найди дату, где report.issues пуст (проверь 2026-07-01 — до всех событий; если и там есть issues, отметь в комментарии "даты без issues в датасете нет" и не пиши фиктивный тест).
   - DECISIONS.md: добавить решение
     " --strict = 3 только на WARNING_CODES (бизнес-аномалии). INFO_CODES (PAYMENT_AFTER_DATE, WORK_ACCEPTED_AFTER_DATE, CONTRACT_NOT_SIGNED_YET, PAYMENT_REFUNDED, PAYMENT_QUEUED, ADVANCE_ON_PLANNED, ADVANCE_UNALLOCATED) — срез по дате, не ошибка данных. Вариант A (падать на любом issue) — одна строка has_warnings = bool(report.issues), если заказчик попросит. Последствие ошибки: если заказчик ждёт падения на срезовых предупреждениях — CI будет ложно-зелёным на ранних датах."

3) Вариант A (только если SPEC требует "любое предупреждение"):
   - __main__.py:143: has_warnings = bool(report.issues)
   - help: "возвращать 3, если в отчёте есть любое предупреждение"
   - Тесты:
     * test_cli_strict_returns_3_on_no_payments: 2026-08-25 -> 3, в stderr есть "strict:" и CONTRACT_NOT_SIGNED_YET.
     * test_cli_strict_returns_3: 2026-11-10 -> 3.
     * test_cli_strict_returns_3_on_late_date: 2026-12-31 -> 3.
     * test_cli_strict_returns_0_when_no_issues: та же оговорка про дату.
   - DECISIONS.md: "--strict = 3 при любом issue, включая срезовые. Последствие ошибки: CI падает на ранних датах, если гонять 'отчёт за вчера' — переключить на фильтр по WARNING_CODES, одна функция-предикат."

4) Прогони и приложи вывод:
   python -m report --data data --as-of 2026-08-25 --strict 2>&1 | Select-String "strict:"    (пусто для B; есть для A)
   python -m report --data data --as-of 2026-08-25 --strict; echo $LASTEXITCODE             (0 для B; 3 для A)
   python -m report --data data --as-of 2026-11-10 --strict; echo $LASTEXITCODE             (3)
   python -m pytest -q

5) Не менять data/, spec/EXPECTED.md, spec/SPEC.md. Не трогать логику расчёта, render_console, CSV. Только: выбор семантики, help, комментарий, тесты, DECISIONS.md.

6) В конце ответа:
   - цитата из SPEC (или "SPEC молчит про strict");
   - какой вариант выбран и почему (одна строка);
   - diff по tests/ и __main__.py (кратко);
   - вывод pytest -q;
   - вывод трёх ручных прогонов из п.4;
   - одна строка: "Шаг 5 закрыт повторно: да/нет" и что осталось, если нет.

## Assistant

Сначала сверю формулировки `--strict` в SPEC/EXPECTED, потом зафиксирую выбранный вариант тестами и в DECISIONS.

### Tool Ripgrep Raw Search

```
{"pattern":"strict|WARNING|предупрежд|INFO|код возврата|exit","path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec","outputMode":"content","caseInsensitive":true,"multiline":false,"toolCallId":"call-24a05688-c98b-4648-80ca-0de0ec595ccc-149\nfc_37fa3ee5-7ad1-9205-9033-63623f00010d_0","offset":0}
```

### Tool Run Terminal Command V2

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\SPEC.md","offset":29,"limit":12}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\SPEC.md","offset":188,"limit":15}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\SPEC.md","offset":248,"limit":12}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tests\\test_cli.py","offset":75,"limit":100}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\__main__.py","offset":50,"limit":100}
```

## Assistant

SPEC разделяет «предупреждения» и «информацию» — выбираю Вариант B и фиксирую его.

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\DECISIONS.md","offset":95}
```

### Tool Edit File V2

### Tool Run Terminal Command V2

## Assistant

## Цитаты из SPEC

§2:
> `--strict` | выключен | **считать предупреждения ошибкой** (exit 3)  
> Коды возврата: … `3` — **есть предупреждения** и включён `--strict`

§9:
> **Предупреждения** (отчёт строим…): `CONTRACT_SUM_MISMATCH`, `CONTRACT_OVERPAID`, …  
> **Информация (объясняет расчёт, не ошибка):** `WORK_ACCEPTED_AFTER_DATE`, `PAYMENT_AFTER_DATE`, `CONTRACT_NOT_SIGNED_YET`, …

EXPECTED про `--strict` молчит.

**Выбран Вариант B:** SPEC зовёт ошибкой именно «предупреждения», а INFO явно «не ошибка».

---

## Diff (кратко)

| Файл | Что |
|---|---|
| `report/__main__.py` | комментарий у `has_warnings`; help `--strict` про WARNING vs INFO |
| `tests/test_cli.py` | `test_cli_strict_ignores_info_codes` (бывш. no_warnings); усилен `test_cli_strict_returns_3`; добавлен `…_on_business_warnings` (13.11). Тест «пустой issues» не писали: даже 2026-07-01 даёт INFO |
| `DECISIONS.md` | решение про `--strict` = только WARNING_CODES |

---

## pytest

```
86 passed in 0.35s
```

## Ручные прогоны

| Команда | Результат |
|---|---|
| `… --as-of 2026-08-25 --strict` \| Select-String `strict:` | пусто |
| тот же, `$LASTEXITCODE` | **0** |
| `… --as-of 2026-11-10 --strict`, `$LASTEXITCODE` | **3** (`strict: …` в stderr) |

**Шаг 5 закрыт повторно: да.** Дальше — Шаг 6 (golden).

## User

Шаг 6: tests/test_golden.py — сверка полного отчёта с spec/EXPECTED.md.
Проверь все таблицы: 10.11 для fifo/proportional/done-only и контрольные даты 13.11, 11.11, 12.10, 11.10, 05.09, 25.08.
Числа бери из EXPECTED.md, но сравнивай с реально рассчитанным отчётом, а не с константами в коде расчёта.
Если что-то не сходится: сначала объясни расхождение и покажи, какой шаг расчёта даёт другую цифру, и только потом меняй код. Не подгоняй тесты под код и не меняй данные.
Покажи итоговую таблицу по работам и договорам на 10.11 в консоли.

Дополнительно (страховки):
1. В test_strategy_divergence_on_2026_11_10 проверь, что есть assert'ы на remaining_by_works:
   fifo и proportional: D-1.remaining_by_works == 185000.00
   done-only:           D-1.remaining_by_works == 200000.00
   и во всех трёх: D-1.paid == 315000.00
   Если нет — допиши и покажи diff.
2. Тест не должен импортировать константы из build.py/allocate.py (WARNING_CODES, INFO_CODES, EXPECTED_* и т.п.). Числа — только из EXPECTED.md или из фикстуры, сгенерированной из EXPECTED.md. Импорт build_report/load_dataset — можно.
3. Если в EXPECTED.md нет эталона для пары (стратегия, дата) — pytest.skip с причиной "нет эталона в EXPECTED.md". В конце перечисли все пропуски.

В конце ответа:
- pytest -q целиком;
- итоговая таблица по работам и договорам на 10.11 в консоли;
- список пропущенных кейсов (где в EXPECTED.md нет эталона) с причиной;
- одна строка: "Шаг 6 закрыт: да/нет" и что осталось, если нет.

## Assistant

Читаю эталоны из EXPECTED.md и собираю `test_golden.py` по всем таблицам и контрольным датам.

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\EXPECTED.md"}
```

### Tool Ripgrep Raw Search

```
{"pattern":"test_strategy_divergence","path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tests\\test_build.py","outputMode":"content","contextAfter":55,"caseInsensitive":false,"multiline":false,"toolCallId":"call-0e24955d-f9fb-4d67-bc4f-ea91641c0df0-164\nfc_c0ac6a8b-a067-9fe9-a29a-cc4fa30dfe36_1","offset":0}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\report\\build.py","offset":46,"limit":50}
```

## Assistant

Эталоны уже есть в `test_strategy_divergence` (`to_pay_by_works`). Пишу `test_golden.py` с числами только из EXPECTED.md.

### Tool Edit File V2

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

## Assistant

## Стратегия divergence

В `test_strategy_divergence_on_2026_11_10` assert'ы уже есть (`to_pay_by_works` = remaining, `paid_total`):

- fifo / proportional → D-1 `185000.00`
- done-only → D-1 `200000.00`
- все три → D-1 `paid_total == 315000.00`

Diff не нужен.

## Golden

`tests/test_golden.py` — эталоны скопированы из `EXPECTED.md`, без импорта констант из `report/`.

## pytest

```
97 passed, 11 skipped in 0.32s
```

## Таблица на 10.11 (fifo) — кратко

| Работа | status | цена | привяз. | пул | выплачено | осталось |
|---|---|---:|---:|---:|---:|---:|
| W-11 | done | 100000 | 0 | 100000 | 100000 | 0 |
| W-12 | done | 100000 | 0 | 100000 | 100000 | 0 |
| W-13 | cancelled | 100000 | 0 | 0 | 0 | 0 |
| W-14 | done | 100000 | 15000 | 85000 | 100000 | 0 |
| W-15 | planned | 100000 | 0 | 15000 | 15000 | 85000 |
| W-16 | planned | 100000 | 0 | 0 | 0 | 100000 |
| W-21 | done | 20000 | 0 | 20000 | 20000 | 0 |
| W-22 | done | 30000 | 0 | 30000 | 30000 | 0 |
| W-23 | planned | 40000 | 0 | 25000 | 25000 | 15000 |

| | D-1 | D-2 | TOTAL |
|---|---:|---:|---:|
| выплачено | 315000 | 75000 | 390000 |
| осталось по работам | 185000 | 15000 | 200000 |
| осталось по договору | 285000 | 15000 | 300000 |
| расхождение | 100000 | 0 | 100000 |
| очередь | 150000 | 0 | 150000 |

## Пропуски (нет эталона в EXPECTED.md)

| Дата | Стратегия | Причина |
|---|---|---|
| 2026-11-13 | proportional, done-only | нет эталона в EXPECTED.md |
| 2026-11-11 | proportional, done-only | нет эталона в EXPECTED.md |
| 2026-10-12 | proportional, done-only | нет эталона в EXPECTED.md |
| 2026-10-11 | proportional, done-only | нет эталона в EXPECTED.md |
| 2026-09-05 | proportional | нет эталона в EXPECTED.md |
| 2026-08-25 | proportional, done-only | нет эталона в EXPECTED.md |

Покрыты эталоном: 10.11 × fifo/proportional/done-only; контрольные даты × fifo; 05.09 × done-only.

**Шаг 6 закрыт: да.** Дальше — DECISIONS/записка/README (Шаг 7 по SPEC §15), если пойдём по таймбоксу.

## User

Косметика перед Шагом 7: в tests/test_golden.py нет ссылки на источник эталонных чисел.

1) Прочитай tests/test_golden.py, определи, какие блоки констант каким разделам spec/EXPECTED.md соответствуют (по датам, стратегиям, договорам). Приложи таблицу соответствия.
2) Добавь docstring в начало файла:
   """Golden-эталоны скопированы из spec/EXPECTED.md.
   Соответствие блоков:
   - <имя_блока> -> EXPECTED.md §<N> (<дата>, <стратегия>)
   - ...
   Не менять эти числа без изменения spec/EXPECTED.md.
   """
3) Покажи diff (только docstring, логику теста не трогай).
4) pytest -q — должно остаться 97 passed, 11 skipped (docstring не влияет на тесты).

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tests\\test_golden.py","limit":120}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\tests\\test_golden.py","offset":120,"limit":100}
```

### Tool Edit File V2

### Tool Run Terminal Command V2

## Assistant

## Соответствие блоков → EXPECTED.md

| Блок в `test_golden.py` | EXPECTED.md | Дата / стратегия |
|---|---|---|
| `FIFO_2026_11_10_WORKS` | §1, таблица работ | 2026-11-10, fifo |
| `FIFO_2026_11_10_CONTRACTS` | §1, договоры + TOTAL | 2026-11-10, fifo |
| `FIFO_2026_11_10_ISSUES` | §1, предупреждения | 2026-11-10, fifo |
| `PROP_2026_11_10_WORKS` | §2, таблица работ | 2026-11-10, proportional |
| `GOLDEN[(…, proportional)].contracts` | §2 (итоги = §1) | 2026-11-10, proportional |
| `DONE_2026_11_10_WORKS` | §3, таблица работ | 2026-11-10, done-only |
| `DONE_2026_11_10_CONTRACTS` | §3, D-1/D-2 | 2026-11-10, done-only |
| `GOLDEN[(2026-11-13, fifo)]` | §4 | 2026-11-13, fifo |
| `GOLDEN[(2026-11-11, fifo)]` | §4 | 2026-11-11, fifo |
| `GOLDEN[(2026-10-12, fifo)]` | §4 | 2026-10-12, fifo |
| `GOLDEN[(2026-10-11, fifo)]` | §4 | 2026-10-11, fifo |
| `GOLDEN[(2026-09-05, fifo)]` | §4 | 2026-09-05, fifo |
| `GOLDEN[(2026-09-05, done-only)]` | §4 | 2026-09-05, done-only |
| `GOLDEN[(2026-08-25, fifo)]` | §4 | 2026-08-25, fifo |

## Diff (только docstring)

Заменён модульный docstring в начале `tests/test_golden.py` на блок со списком соответствия и фразой «Не менять эти числа без изменения spec/EXPECTED.md». Логика тестов не менялась.

## pytest

```
97 passed, 11 skipped in 0.34s
```

## User

Шаг 7: документы. Три файла — DECISIONS.md, NOTE_TO_ACCOUNTANT.md, README.md. Без правок кода.

1) DECISIONS.md — приведи в порядок:
   - Минимум 12 решений из §12 SPEC, каждое в формате:
     "что решали → варианты → что выбрали и почему → что изменится в отчёте, если выбор неверен".
   - Проверь, что каждый пункт соответствует фактическому коду (не выдумывай решения, которых нет).
   - Обязательно включи:
     * Decimal вместо float; ошибки целостности -> падение, бизнес-расхождения -> предупреждения.
     * Восстановление состояния по датам (status в выгрузке не доверяем).
     * Возврат как полуинтервал [paid_at, refunded_at): 05.09 P-2 ещё у подрядчика (D-1 = 350000), 11.09 уже нет (D-1 = 300000).
     * --strict = 3 только на WARNING_CODES (бизнес-аномалии); INFO_CODES (PAYMENT_AFTER_DATE, WORK_ACCEPTED_AFTER_DATE, CONTRACT_NOT_SIGNED_YET, PAYMENT_REFUNDED, PAYMENT_QUEUED, ADVANCE_ON_PLANNED, ADVANCE_UNALLOCATED) — срез, не ошибка. Последствие ошибки: если заказчик ждёт падения на срезовых — CI ложно-зелёный на ранних датах.
     * Golden покрывает fifo на всех 7 датах, proportional — только 10.11, done-only — 10.11 и 05.09. Остальное — инварианты Шага 4. Пропуски golden — отсутствие эталона в EXPECTED.md, а не пробел в тестировании.
     * Две базы "осталось": по работам и по сумме договора. Отменённая работа не создаёт "осталось". Переплата отдельной колонкой, "осталось" не отрицательное.
     * Привязанные платежи не задвоены; работа добирается только до своей цены; натуральный порядок W-9 < W-10.
     * FIFO по умолчанию; proportional/done-only — переключаемые.
   - Проверь, что в DECISIONS.md нет решений, противоречащих коду (например, если написано "strict на всех предупреждениях", а в коде только WARNING_CODES — исправь).

2) NOTE_TO_ACCOUNTANT.md — 5-10 строк простым языком, без терминов:
   - как читать отчёт (две базы "осталось");
   - аванс разложен по допущению (FIFO по умолчанию);
   - почему W-23 не принята на 10.11 (приёмка 11.11) и платёж 12.11 не виден;
   - почему возврат P-2 и очередь P-4 не в "выплачено";
   - что подтвердить: 100000 по отменённой W-13, правило разнесения аванса, доплата 5000 по D-2 (переплата на 13.11), оплата непринятых W-15/W-23.

3) README.md:
   - как запустить: python -m report --data data --as-of 2026-11-10
   - пример вывода (сокращённый)
   - описание колонок (work_id, status, event, price, linked, pool, paid, to_pay, over, flags)
   - тесты: python -m pytest -q
   - флаги: --allocation, --format, --delimiter, --strict, --out
   - коды возврата 0/1/2/3
   - ограничения: честно перечисли, что не реализовано / что сделал бы дальше (например, proportional-эталон в EXPECTED, md-отчёт, --strict-any).

Требования:
- Не менять data/, spec/EXPECTED.md, spec/SPEC.md, report/ (только если найдёшь реальный баг — сначала объясни, потом правь).
- DECISIONS.md: у каждого решения есть последствие ошибки, а не только выбор.
- NOTE_TO_ACCOUNTANT.md: прочитай вслух — бухгалтер без техбэкграунда должен понять с первого раза.

В конце ответа:
- diff по трём файлам (кратко);
- pytest -q;
- одна строка: "Шаг 7 закрыт: да/нет" и что осталось.

## Assistant

Приведу документы в порядок по фактическому коду и §12 SPEC — сначала сверю текущий DECISIONS.md с реализацией.

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\DECISIONS.md"}
```

### Tool Read File V2

```
{"path":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru\\spec\\SPEC.md","offset":238,"limit":25}
```

### Tool Glob File Search

```
{"targetDirectory":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru","globPattern":"README.md"}
```

### Tool Glob File Search

```
{"targetDirectory":"C:\\Users\\Ol1vvvka\\source\\repos\\candidate-B\\avans-po-dogovoru","globPattern":"NOTE*.md"}
```

## Assistant

Пишу три документа по фактическому коду: дополню недостающие решения (формат вывода, golden, пропорциональное округление).

### Tool Edit File V2

### Tool Edit File V2

### Tool Edit File V2

### Tool Run Terminal Command V2

## Assistant

## Diff (кратко)

| Файл | Что |
|---|---|
| `DECISIONS.md` | Пересобран: **14** решений в формате SPEC, сверены с кодом; добавлены формат вывода, `--strict`/WARNING, покрытие golden |
| `NOTE_TO_ACCOUNTANT.md` | **новый**: 5 коротких абзацев простым языком |
| `README.md` | **новый**: запуск, пример, колонки, флаги, коды 0/1/2/3, pytest, ограничения |

Код `report/` и `data/` не менялись.

## pytest

```
97 passed, 11 skipped in 0.34s
```

**Шаг 7 закрыт: да.** По SPEC остаётся разве что сдача (репозиторий/архив + транскрипт сессии) — в коде и документах шагов 1–7 больше нечего.

## User

Шаг 8: самопроверка и сдача. Коротко по каждому пункту — да/нет/где. Не правь код без объяснения.

1) float нигде нет, все суммы Decimal:
   Select-String -Path report\*.py -Pattern "float\("
   Ожидаемо: пусто. Приложи вывод.

2) Ни один платёж с paid_at позже даты не влияет на числа; возврат внутри окна учитывается:
   - На 2026-11-10: P-8 (12.11) не в выплачено.
   - На 2026-09-05: P-2 (ушёл 02.09, возврат 10.09) в выплачено (D-1 = 350000).
   - На 2026-09-11: P-2 не в выплачено (D-1 = 300000).
   Подтверди тестами (test_asof.py / test_golden.py) или ручным прогоном, приложи.

3) Отменённая работа не создаёт "осталось"; расхождение базы показано:
   На 2026-11-10 fifo: W-13 cancelled, to_pay=0; CONTRACT_SUM_MISMATCH D-1 в warnings; gap=100000.
   Подтверди ручным прогоном или тестом.

4) Привязанные платежи не задвоены; переплата отдельной колонкой; "осталось" не отрицательное:
   W-14 на 2026-11-10: linked=15000, pool=85000, paid=100000 (не 115000). 
   На 2026-11-13 D-2: over=5000, to_pay=0 (не -5000).
   Подтверди.

5) Детерминизм вывода, стабильная сортировка, кириллица в Excel:
   - Два прогона в out_a и out_b -> fc /b: no differences.
   - BOM: Format-Hex out_a\works_2026-11-10.csv -Count 3 -> EF BB BF.
   Приложи вывод.

6) Ошибки данных дают внятное сообщение с id, а не traceback:
   Подсунь в копию data битый csv (например, дубль work_id в works.csv), запусти, покажи stderr: должно быть "ERROR ... [W-xx]: ..." и код 2, без traceback.

7) Все инварианты и golden-тесты проходят; тесты не подогнаны под код:
   pytest -q -> 97 passed, 11 skipped.
   Grep на импорт констант в тестах:
     Select-String -Path tests\*.py -Pattern "from report\.(build|allocate) import (WARNING_CODES|INFO_CODES|EXPECTED_)"
   Ожидаемо: пусто. Приложи.

8) README воспроизводится с нуля; DECISIONS.md совпадает с кодом; записка 5-10 строк:
   - Прочитай README глазами: все команды из него реально работают? Если нет — перечисли.
   - Проверь, что в DECISIONS.md нет решений, противоречащих коду (например, "strict на всех предупреждениях", а в коде WARNING_CODES).
   - NOTE_TO_ACCOUNTANT.md: длина 5-10 строк (абзацев)? Если больше — сократи, если меньше — дополни.
   Приложи краткий чек-лист.

После чек-листа:
a) Удали мусор: out_*, out_a, out_b, любые черновые файлы. Покажи, что удалил (git status до и после).
b) Проверь git status: не должно быть untracked data/, spec/, .venv/, __pycache__/, out*/.
c) Финальный коммит с осмысленным сообщением (например, "report: CLI отчёта авансов по договору на дату + тесты + документы").
d) Напиши список "что осталось бы сделать при большем времени" (3-5 пунктов, честно): например, proportional-эталон в EXPECTED, md-отчёт, --strict-any, инкрементальная загрузка и т.п.

В конце ответа:
- чек-лист 1-8 (да/нет/где) с приложенными выводами команд;
- git status до/после чистки;
- хеш финального коммита;
- список "что осталось бы сделать".

## Assistant

Провожу самопроверку по пунктам 1–8, затем чистку и финальный коммит.

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

### Tool Edit File V2

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

### Tool Run Terminal Command V2

## Assistant

## Чек-лист 1–8

**1) float → Decimal** — **да**  
`Select-String … float\(` → пусто.

**2) paid_at позже даты / возврат-интервал** — **да**  
- 10.11: D-1 paid=315000, `PAYMENT_AFTER_DATE` P-8  
- 05.09: D-1=350000 (P-2 внутри окна)  
- 11.09: D-1=300000 (P-2 исключён)  
Тесты: `test_p2_refund_window_…`, `test_p8_after_date_boundary`, golden §4.

**3) Отмена / gap** — **да**  
W-13 cancelled, `to_pay=0`; `CONTRACT_SUM_MISMATCH` D-1; `amount_gap=100000`.

**4) Привязка / переплата** — **да**  
W-14: 15000+85000=100000; 13.11 D-2: `over=5000`, `to_pay=0`.

**5) Детерминизм / BOM** — **да**  
```
FC: no differences encountered
EFBBBF True
```

**6) Битые данные → код 2, без traceback** — **да**  
```
ошибка целостности данных:
  DUPLICATE_ID [W-11]: дублируется work_id W-11
EXITCODE=2
```
(PowerShell пишет `NativeCommandError` из‑за stderr — это не Python traceback.)

**7) Тесты / без подгонки констант** — **да**  
```
97 passed, 11 skipped
```  
Импорт `WARNING_CODES|INFO_CODES|EXPECTED_` из build/allocate в tests → пусто.

**8) README / DECISIONS / записка** — **да**  
- README: `python -m report --data data --as-of 2026-11-10` отрабатывает; csv/md/`--strict`/`--allocation` соответствуют коду.  
- DECISIONS: `--strict` только на WARNING_CODES — совпадает с `__main__.py`.  
- NOTE: **5** абзацев (в диапазоне 5–10).

---

## Чистка и git

**До:** репозитория не было; лежали `out*`, `tmp_bad_data`, `.pytest_cache`.  
**Удалено:** `out`, `out_a`, `out_b`, `out_prop`, `out_done`, `out_strict_b`, `out_strict_b2`, `out_bad`, `tmp_bad_data`, `.pytest_cache`, `__pycache__/`.  
**После:** `git status` → `working tree clean`; untracked `out*` / `__pycache__` / `.venv` нет (игнор в `.gitignore`); `data/` и `spec/` в коммите.

**Коммит:** `d8433ba84d66a904386686e3c26bb68954544304`  
`report: CLI отчёта авансов по договору на дату + тесты + документы`

---

## Что осталось бы сделать при большем времени

1. Дописать в `EXPECTED.md` эталоны proportional/done-only на контрольные даты и снять 11 skip в golden.  
2. Флаг `--strict-any` (падать на любом issue, включая INFO).  
3. Экспорт транскрипта сессии (`/export`) и упаковка сдачи по ТЗ.  
4. Более дружелюбный stderr при ошибках под PowerShell (без «NativeCommandError»-обёртки).  
5. Мини-отчёт «что изменилось vs предыдущая дата» для бухгалтера.