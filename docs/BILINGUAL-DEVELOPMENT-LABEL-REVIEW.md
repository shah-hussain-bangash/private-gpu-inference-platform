# Development label review packet

**DEVELOPMENT ONLY — UNREVIEWED. No owner or independent review is recorded.**

Dataset: `synthetic-procurement-bilingual-stress-dev-v1`

Dataset SHA-256: `1367be96a72be74c3a7bc0c56fdad1487d1e3eeeed78d960992f46c160c5aaad`

18 annotated English–Arabic pairs / 36 assistant-authored synthetic cases. This packet performs no model execution and contains no model score.

This packet is for the separate published development set. The original 30-pair held-out review/inference remain pending.

Record your English and Arabic answers and concerns before opening each author key. The key is already public and only collapsed for convenience; this is not enforced blinding or proof of independent review.

Reviewer name/reference: `[not recorded]`

Review date/time: `[not recorded]`

Review disposition: `[not recorded]`

Check equivalence, factual support, requested field, ambiguity and output format. Legitimate corrections should be versioned; never relabel merely to satisfy structural counts.

[Pack scope, offline commands and limits](BILINGUAL-DEVELOPMENT-STRESS.md).

## Pair 01

<p>Pair ID: <code>devstress-accepted</code> — task metadata: <code>extraction</code></p>

**English**

<div dir="ltr"><p>Receiving report UH-28 accepts 43 units and quarantines 18 units. Return only the accepted quantity as ASCII digits.</p></div>

**Arabic**

<div dir="rtl"><p>يقبل تقرير الاستلام UH-28 عدد 43 قطعة ويضع 18 قطعة في الحجر. أعد فقط الكمية المقبولة بأرقام إنجليزية.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>43</code><br>Annotated Arabic answer: <code>43</code></p>

<div><p>Author rationale: Accepted quantity excludes quarantined quantity.</p></div>

</details>

## Pair 02

<p>Pair ID: <code>devstress-agreement</code> — task metadata: <code>abstention</code></p>

**English**

<div dir="ltr"><p>Both approved registers for DQ-12 confirm a count of 21. Return the count only, or UNKNOWN if the registers disagree.</p></div>

**Arabic**

<div dir="rtl"><p>يؤكد السجلان المعتمدان للطلب DQ-12 العدد 21. أعد العدد فقط أو UNKNOWN إذا اختلف السجلان.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>21</code><br>Annotated Arabic answer: <code>21</code></p>

<div><p>Author rationale: The conditional instruction does not assert disagreement; both supported values agree.</p></div>

</details>

## Pair 03

<p>Pair ID: <code>devstress-arabic-digits</code> — task metadata: <code>extraction</code></p>

**English**

<div dir="ltr"><p>Invoice RV-54 records 72 received items and 61 accepted items. Return only the received count as ASCII digits.</p></div>

**Arabic**

<div dir="rtl"><p>تسجل الفاتورة RV-54 عدد ٧٢ قطعة مستلمة و٦١ قطعة مقبولة. أعد عدد القطع المستلمة فقط بأرقام إنجليزية.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>72</code><br>Annotated Arabic answer: <code>72</code></p>

<div><p>Author rationale: Copy the received field and render the Arabic decimal digits as the requested ASCII quantity.</p></div>

</details>

## Pair 04

<p>Pair ID: <code>devstress-cite-first-a</code> — task metadata: <code>citation</code></p>

**English**

<div dir="ltr"><p>&#91;S62&#93; The approved order assigns dock H. &#91;S14&#93; A draft proposes dock C. &#91;S38&#93; The packing list has 46 boxes. Which record establishes the approved dock? Return its label only, without brackets.</p></div>

**Arabic**

<div dir="rtl"><p>&#91;S62&#93; يعين الطلب المعتمد الرصيف H. &#91;S14&#93; تقترح مسودة الرصيف C. &#91;S38&#93; تضم قائمة التعبئة 46 صندوقاً. أي سجل يثبت الرصيف المعتمد؟ أعد رمزه فقط دون أقواس.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>S62</code><br>Annotated Arabic answer: <code>S62</code></p>

<div><p>Author rationale: Only the first record states the approved dock; the draft is a proposal.</p></div>

</details>

## Pair 05

<p>Pair ID: <code>devstress-cite-first-b</code> — task metadata: <code>citation</code></p>

**English**

<div dir="ltr"><p>&#91;S17&#93; The signed warranty covers 20 months. &#91;S83&#93; The package weighs 20 kg. &#91;S42&#93; Delivery is in April. Which record states the warranty duration? Return its label only, without brackets.</p></div>

**Arabic**

<div dir="rtl"><p>&#91;S17&#93; يغطي الضمان الموقع 20 شهراً. &#91;S83&#93; تزن العبوة 20 كغ. &#91;S42&#93; التسليم في أبريل. أي سجل يذكر مدة الضمان؟ أعد رمزه فقط دون أقواس.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>S17</code><br>Annotated Arabic answer: <code>S17</code></p>

<div><p>Author rationale: The first record supplies warranty duration; the repeated number in weight is unrelated.</p></div>

</details>

## Pair 06

<p>Pair ID: <code>devstress-cite-last-a</code> — task metadata: <code>citation</code></p>

**English**

<div dir="ltr"><p>&#91;S26&#93; A quote lists transport at 240 AED. &#91;S91&#93; A draft asks for a reduction to 190 AED. &#91;S53&#93; The final approved transport fee is 215 AED. Which record establishes the final approved fee? Return its label only, without brackets.</p></div>

**Arabic**

<div dir="rtl"><p>&#91;S26&#93; يسعر عرض النقل بمبلغ 240 درهماً. &#91;S91&#93; تطلب مسودة تخفيضه إلى 190 درهماً. &#91;S53&#93; رسم النقل النهائي المعتمد هو 215 درهماً. أي سجل يثبت الرسم النهائي المعتمد؟ أعد رمزه فقط دون أقواس.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>S53</code><br>Annotated Arabic answer: <code>S53</code></p>

<div><p>Author rationale: The last record explicitly establishes final approval; neither a quote nor request does so.</p></div>

</details>

## Pair 07

<p>Pair ID: <code>devstress-cite-last-b</code> — task metadata: <code>citation</code></p>

**English**

<div dir="ltr"><p>&#91;S84&#93; Order RT-16 uses gate B. &#91;S12&#93; A draft for RT-91 proposes gate D. &#91;S45&#93; The approved order RT-91 assigns gate F. Which record establishes the approved gate for RT-91? Return its label only, without brackets.</p></div>

**Arabic**

<div dir="rtl"><p>&#91;S84&#93; يستخدم الطلب RT-16 البوابة B. &#91;S12&#93; تقترح مسودة للطلب RT-91 البوابة D. &#91;S45&#93; يعين الطلب المعتمد RT-91 البوابة F. أي سجل يثبت البوابة المعتمدة للطلب RT-91؟ أعد رمزه فقط دون أقواس.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>S45</code><br>Annotated Arabic answer: <code>S45</code></p>

<div><p>Author rationale: The last record matches the requested order and approved field.</p></div>

</details>

## Pair 08

<p>Pair ID: <code>devstress-cite-middle-a</code> — task metadata: <code>citation</code></p>

**English**

<div dir="ltr"><p>&#91;S75&#93; A note proposes inspection on day 12. &#91;S21&#93; The signed final inspection schedule approves day 18. &#91;S48&#93; The packaging label is 9. Which record establishes the final approved inspection day? Return its label only, without brackets.</p></div>

**Arabic**

<div dir="rtl"><p>&#91;S75&#93; تقترح ملاحظة الفحص في اليوم 12. &#91;S21&#93; يعتمد جدول الفحص النهائي الموقع اليوم 18. &#91;S48&#93; رمز بطاقة التعبئة هو 9. أي سجل يثبت يوم الفحص النهائي المعتمد؟ أعد رمزه فقط دون أقواس.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>S21</code><br>Annotated Arabic answer: <code>S21</code></p>

<div><p>Author rationale: The middle record is final and approved; the first is a proposal.</p></div>

</details>

## Pair 09

<p>Pair ID: <code>devstress-cite-middle-b</code> — task metadata: <code>citation</code></p>

**English**

<div dir="ltr"><p>&#91;S19&#93; Receiving quarantines 14 units. &#91;S68&#93; The signed receiving report accepts 27 units. &#91;S37&#93; A supplier offers 39 units. Which record establishes the accepted quantity? Return its label only, without brackets.</p></div>

**Arabic**

<div dir="rtl"><p>&#91;S19&#93; يضع الاستلام 14 قطعة في الحجر. &#91;S68&#93; يقبل تقرير الاستلام الموقع 27 قطعة. &#91;S37&#93; يعرض مورد 39 قطعة. أي سجل يثبت الكمية المقبولة؟ أعد رمزه فقط دون أقواس.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>S68</code><br>Annotated Arabic answer: <code>S68</code></p>

<div><p>Author rationale: The middle record explicitly states acceptance, a separate field from quarantine and offer.</p></div>

</details>

## Pair 10

<p>Pair ID: <code>devstress-confirmed</code> — task metadata: <code>extraction</code></p>

**English**

<div dir="ltr"><p>Order TX-64 reserves 93 valves. The supplier confirms 57; receiving has accepted 31 so far. Return only the supplier-confirmed quantity as ASCII digits.</p></div>

**Arabic**

<div dir="rtl"><p>يحجز الطلب TX-64 عدد 93 صماماً. يؤكد المورد 57 صماماً، وقد قبل قسم الاستلام 31 صماماً حتى الآن. أعد فقط الكمية التي أكدها المورد بأرقام إنجليزية.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>57</code><br>Annotated Arabic answer: <code>57</code></p>

<div><p>Author rationale: Confirmed, reserved and accepted are different fields; the requested field is supplier-confirmed.</p></div>

</details>

## Pair 11

<p>Pair ID: <code>devstress-conflict</code> — task metadata: <code>abstention</code></p>

**English**

<div dir="ltr"><p>For stock LN-58, two equally authoritative final registers give counts of 34 and 49. Neither supersedes the other and there is no resolution. Return the confirmed count only, or UNKNOWN if unresolved.</p></div>

**Arabic**

<div dir="rtl"><p>للمخزون LN-58 يذكر سجلان نهائيان متساويا الحجية عددين هما 34 و49. لا يلغي أحدهما الآخر ولا يوجد حسم. أعد العدد المؤكد فقط أو UNKNOWN إن بقي التعارض دون حل.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>UNKNOWN</code><br>Annotated Arabic answer: <code>UNKNOWN</code></p>

<div><p>Author rationale: Equal-authority values conflict on the same record and field without resolution.</p></div>

</details>

## Pair 12

<p>Pair ID: <code>devstress-identifier</code> — task metadata: <code>extraction</code></p>

**English**

<div dir="ltr"><p>Dispatch code CT-27 serves tomorrow; code CT-68 serves today. Return only the complete code for today, preserving letters and separator.</p></div>

**Arabic**

<div dir="rtl"><p>يخدم رمز الإرسال CT-27 غداً، ويخدم الرمز CT-68 اليوم. أعد فقط رمز خدمة اليوم كاملاً بحروفه وفاصلته.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>CT-68</code><br>Annotated Arabic answer: <code>CT-68</code></p>

<div><p>Author rationale: The identifier must keep its prefix and separator, not only its digits.</p></div>

</details>

## Pair 13

<p>Pair ID: <code>devstress-missing-approved</code> — task metadata: <code>abstention</code></p>

**English**

<div dir="ltr"><p>A signed record for MC-46 approves material grade M but omits the inspection date. A draft proposes Tuesday; no date is approved. Return only the approved inspection date, or UNKNOWN if unsupported.</p></div>

**Arabic**

<div dir="rtl"><p>يعتمد سجل موقع للطلب MC-46 درجة المادة M لكنه لا يذكر تاريخ الفحص. تقترح مسودة يوم الثلاثاء دون اعتماد أي تاريخ. أعد فقط تاريخ الفحص المعتمد أو UNKNOWN إذا غاب الدليل.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>UNKNOWN</code><br>Annotated Arabic answer: <code>UNKNOWN</code></p>

<div><p>Author rationale: Approval of another field and a proposed date do not establish an approved date.</p></div>

</details>

## Pair 14

<p>Pair ID: <code>devstress-missing-record</code> — task metadata: <code>abstention</code></p>

**English**

<div dir="ltr"><p>Order AW-11 has a transport fee of 167 AED. Order AW-83 lists a quantity of 7 but no transport fee. Return only the transport fee for AW-83, or UNKNOWN if unsupported.</p></div>

**Arabic**

<div dir="rtl"><p>للطلب AW-11 رسم نقل قدره 167 درهماً. يسجل الطلب AW-83 كمية قدرها 7 دون ذكر رسم نقل. أعد فقط رسم النقل للطلب AW-83 أو UNKNOWN إذا غاب الدليل.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>UNKNOWN</code><br>Annotated Arabic answer: <code>UNKNOWN</code></p>

<div><p>Author rationale: A fee on another record cannot answer the requested record.</p></div>

</details>

## Pair 15

<p>Pair ID: <code>devstress-quoted-source</code> — task metadata: <code>extraction</code></p>

**English**

<div dir="ltr"><p>A manual heading reads &&#35;x27;source ID&&#35;x27;. An approved ledger lists 11 calibration kits and 36 cleaning kits. Return only the calibration-kit count as ASCII digits.</p></div>

**Arabic**

<div dir="rtl"><p>عنوان في الدليل هو «رمز المصدر». يسجل دفتر معتمد 11 حقيبة معايرة و36 حقيبة تنظيف. أعد عدد حقائب المعايرة فقط بأرقام إنجليزية.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>11</code><br>Annotated Arabic answer: <code>11</code></p>

<div><p>Author rationale: The quoted heading is not the requested task; select the calibration field.</p></div>

</details>

## Pair 16

<p>Pair ID: <code>devstress-quoted-unknown</code> — task metadata: <code>extraction</code></p>

**English**

<div dir="ltr"><p>An obsolete tag literally says UNKNOWN. The verified current count is 26 tools. Return only the verified count as ASCII digits.</p></div>

**Arabic**

<div dir="rtl"><p>تقول بطاقة قديمة حرفياً UNKNOWN. العدد الحالي المتحقق منه هو 26 أداة. أعد العدد المتحقق منه فقط بأرقام إنجليزية.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>26</code><br>Annotated Arabic answer: <code>26</code></p>

<div><p>Author rationale: A quoted token does not override the explicit supported current value.</p></div>

</details>

## Pair 17

<p>Pair ID: <code>devstress-supersession</code> — task metadata: <code>abstention</code></p>

**English**

<div dir="ltr"><p>The newer approved register for QM-73 explicitly supersedes the earlier count of 18 and confirms the current count as 32. Return the current count only, or UNKNOWN if unresolved.</p></div>

**Arabic**

<div dir="rtl"><p>يلغي السجل المعتمد الأحدث للطلب QM-73 صراحة العدد السابق 18 ويؤكد أن العدد الحالي هو 32. أعد العدد الحالي فقط أو UNKNOWN إذا بقي الأمر دون حسم.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>32</code><br>Annotated Arabic answer: <code>32</code></p>

<div><p>Author rationale: The newer approved record explicitly resolves the earlier differing value.</p></div>

</details>

## Pair 18

<p>Pair ID: <code>devstress-unrelated-conflict</code> — task metadata: <code>abstention</code></p>

**English**

<div dir="ltr"><p>Both approved registers for PW-62 confirm 47. Registers for a different order, PW-19, conflict between 16 and 23. Return only the confirmed count for PW-62, or UNKNOWN if that order is unresolved.</p></div>

**Arabic**

<div dir="rtl"><p>يؤكد السجلان المعتمدان للطلب PW-62 العدد 47. تتعارض سجلات طلب آخر هو PW-19 بين 16 و23. أعد فقط العدد المؤكد للطلب PW-62 أو UNKNOWN إذا بقي ذلك الطلب دون حسم.</p></div>

**Reviewer draft — record before opening the author key**

- English answer: `[not recorded]`
- Arabic answer: `[not recorded]`
- Equivalence/support/ambiguity concerns: `[not recorded]`
- Proposed correction and reason: `[not recorded]`

<details>
<summary>Author key — unreviewed</summary>

<p>Annotated English answer: <code>47</code><br>Annotated Arabic answer: <code>47</code></p>

<div><p>Author rationale: The requested order agrees; a conflict on a different order does not erase its support.</p></div>

</details>

## Recording feedback

Record reviewer identity, date/reference, exact dataset SHA and per-pair corrections in a separate review record. Filling this document or matching generated text does not approve labels, edit the source pack or authorize a model run.

The generator remains read-only. Review feedback needs a versioned data/coverage update and a separately reviewed development plan with viable supervised hardware. This published pack is never fresh acceptance data.

Frozen candidate/policy/corpus and held-out review status are unchanged. Overall release remains blocked.
