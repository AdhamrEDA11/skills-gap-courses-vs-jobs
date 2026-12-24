# تشغيل n8n على جهازك (تشغيل يدوي)

الفكرة: n8n هنا زرار. لما تدوس عليه بيبعت إشارة لجيت هاب، وجيت هاب بيشغّل المشروع. مفيش أي موعد في n8n، يعني مش بيشتغل لوحده أبداً.
التشغيل اليومي التلقائي بيعمله جيت هاب بمواعيده (00:17، 01:17، 02:17، 03:47، 05:47 و13:07 بتوقيت UTC)، ومش محتاج n8n ولا جهازك.
لو دست الزرار وانت النهارده اتحدّث قبل كده، التشغيل بيقف لوحده ومفيش بيانات بتتكرر.

## 1. تثبيت Node.js (مرة واحدة)
1. افتح https://nodejs.org ونزّل نسخة LTS وثبّتها (Next لحد النهاية).
2. افتح Terminal (على ويندوز: PowerShell).

## 2. شغّل n8n
على ويندوز (PowerShell):
```
npx n8n
```
على ماك أو لينكس:
```
npx n8n
```
أول مرة هياخد دقايق. لما يكتب `Editor is now accessible via: http://localhost:5678` افتح اللينك ده في المتصفح، واعمل حساب محلي (اسم وإيميل وباسورد، كله على جهازك بس).
سيب نافذة Terminal مفتوحة طول ما بتستخدمه. لو قفلتها n8n بيقف، وده عادي.

## 3. اعمل مفتاح جيت هاب (Token)
1. ادخل https://github.com/settings/personal-access-tokens/new
2. Token name: n8n. Repository access: Only select repositories، واختار `skills-gap-courses-vs-jobs`.
3. Repository permissions: Actions = Read and write.
4. Generate token وانسخه. ماتبعتوش لحد في شات، هتحطه في n8n بس.

## 4. استورد الـ workflow
1. في n8n: القايمة (فوق على اليمين) ثم Import from file، واختار `scheduling/n8n_trigger_workflow.json` من المشروع.
2. الـ workflow فيه 7 nodes بتكلم GitHub: Dispatch daily.yml، Find the run، Get run status، Get the stages، Read exported totals، Read model checks، Read source status.
3. افتح أي واحد منهم. في Credential اختار Create new، نوعها Bearer Auth، والصق الـ token في خانة Token (من غير كلمة Bearer). احفظ.
4. افتح كل node من الستة الباقيين واختار نفس الـ credential.

## 5. الإشعار بالنتيجة (ntfy)
الـ workflow بيبعت رسالة واحدة قصيرة في الآخر: أخضر أو أحمر، عدد الوظايف، عدد الكورسات، ولينك التشغيل، على ntfy.sh. اسم الموضوع (topic) سرّي ومش مكتوب في الملفات ولا في الريبو، وبيتخزن في credential جوه n8n.
1. في n8n: Credentials ثم Create credential ثم Custom Auth. الاسم: `ntfy topic`. في خانة JSON اكتب:
```
{"body":{"topic":"اسم-الموضوع-اللي-هتاخده-من-Adham"}}
```
2. افتح الـ node اللي اسمه Send green message و Send red message، واختار الـ credential ده في كل واحد.
3. نزّل تطبيق ntfy على موبايلك واعمل Subscribe على نفس اسم الموضوع.
4. أي حد يعرف الاسم يقدر يقرأ ويبعت على الموضوع، فماتشاركوش ولا تكتبه في أي ملف. لو اتسرّب اعمل اسم جديد وغيّره في الـ credential وفي الـ Subscribe.
5. لو عايز إيميل أو تليجرام بدل ntfy، بدّل الـ node الأخير بـ node Gmail أو Telegram.

## 6. كل مرة عايز تشغّل
افتح n8n، افتح الـ workflow، دوس Execute workflow. الـ workflow بيعمل الآتي بالترتيب:
1. بيبعت Dispatch للـ daily.yml.
2. بيستنى ويلاقي رقم التشغيل الجديد.
3. بيسأل جيت هاب كل 60 ثانية لحد ما التشغيل يخلص.
4. بيقرأ كل خطوة نجحت أو فشلت.
5. لو نجح: بيقرأ الأرقام من ملفات الـ exports ونتايج الـ 72 فحص وحالة كل مصدر، وبيبعت الرسالة الخضرا.
6. لو فشل: بيبعت رسالة حمرا فيها اسم الخطوة اللي فشلت ولينك التشغيل، وبعدين بيقف بخطأ واضح.

لو النهارده اتحدّث بالفعل: التشغيل بيعدّي على كل الخطوات ويقف عند حارس نفس اليوم من غير ما يجمع أو يكرر بيانات. الرسالة بتقول كده صراحة، والأرقام فيها هي أرقام التشغيل اللي اتعمل قبله.
لو عايز تجبره يشتغل حتى لو اتحدّث، شغّله من صفحة Actions بنفسك: https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/actions ثم Run workflow وفعّل خيار force.

## مهم تعرفه
- n8n بيشتغل بس لما الجهاز شغال والـ Terminal مفتوح. جيت هاب مش بيعتمد عليه.
- الـ token بيتخزن جوه n8n على جهازك. لو ضاع اعمل واحد جديد.

## الوضع الحالي في حساب n8n Cloud
الـ credentials الاتنين موجودين ومربوطين: `Bearer Auth account` على الـ 7 nodes اللي بتكلم GitHub، و`ntfy topic` (Custom Auth) على Send green message و Send red message. الـ workflow محفوظ. بيبدأ من Manual Trigger فزرار Publish في n8n مقفول ليه، وده طبيعي لأنه بيشتغل بس لما حد يدوس Execute. اتعمل اختبار بعتنا فيه رسالة لموضوع تجريبي ورسالة للموضوع الخاص، والاتنين وصلوا.
