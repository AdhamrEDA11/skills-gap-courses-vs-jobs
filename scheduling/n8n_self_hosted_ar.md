# تشغيل n8n على جهازك (تشغيل يدوي)

الفكرة: n8n هنا زرار. لما تدوس عليه بيبعت إشارة لجيت هاب، وجيت هاب بيشغّل المشروع. مفيش أي موعد في n8n، يعني مش بيشتغل لوحده أبداً.
التشغيل اليومي التلقائي بيعمله جيت هاب بمواعيده (01:17 و05:47 و13:07 بتوقيت UTC)، ومش محتاج n8n ولا جهازك.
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
2. افتح الـ node اللي اسمه "Run GitHub workflow". في Credential اختار Create new، نوعها Header Auth:
   - Name: `Authorization`
   - Value: `Bearer ` وبعدها المفتاح اللي نسخته (فيه مسافة بعد كلمة Bearer).
3. احفظ.

## 5. كل مرة عايز تشغّل
افتح n8n، افتح الـ workflow، دوس Execute workflow. لما الـ nodes تبقى خضرا، افتح صفحة Actions في الريبو: https://github.com/AdhamrEDA11/skills-gap-courses-vs-jobs/actions وهتلاقي تشغيل جديد.
لو النهارده اتحدّث بالفعل هتلاقيه خلص بسرعة من غير ما يجمع بيانات، وده طبيعي.
لو عايز تجبره يشتغل حتى لو اتحدّث، شغّله من صفحة Actions بنفسك: Run workflow وفعّل خيار force.

## مهم تعرفه
- n8n بيشتغل بس لما الجهاز شغال والـ Terminal مفتوح. جيت هاب مش بيعتمد عليه.
- الـ token بيتخزن جوه n8n على جهازك. لو ضاع اعمل واحد جديد.
