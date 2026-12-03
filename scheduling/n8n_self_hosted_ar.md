# تشغيل n8n على جهازك (خطوات بسيطة)

الفكرة: n8n بيبعت إشارة لجيت هاب كل يوم، وجيت هاب هو اللي بيشغّل المشروع فعلاً. لو n8n مقفول أو الجهاز مطفي، جيت هاب بيشتغل لوحده بمواعيده (01:17 و05:47 و13:07 بتوقيت UTC). فـ n8n مش لازم عشان المشروع يشتغل.
لو الإشارتين وصلوا في نفس اليوم، التشغيل التاني بيقف لوحده ومفيش بيانات بتتكرر.

## 1. تثبيت Node.js (مرة واحدة)
1. افتح https://nodejs.org ونزّل نسخة LTS وثبّتها (Next لحد النهاية).
2. افتح Terminal (على ويندوز: PowerShell).

## 2. شغّل n8n
على ويندوز (PowerShell):
```
$env:GENERIC_TIMEZONE="UTC"
npx n8n
```
على ماك أو لينكس:
```
GENERIC_TIMEZONE=UTC npx n8n
```
أول مرة هياخد دقايق. لما يكتب `Editor is now accessible via: http://localhost:5678` افتح اللينك ده في المتصفح، واعمل حساب محلي (اسم وإيميل وباسورد، كله على جهازك بس).
سيب نافذة Terminal مفتوحة. لو قفلتها n8n بيقف.

## 3. اعمل مفتاح جيت هاب (Token)
1. ادخل https://github.com/settings/personal-access-tokens/new
2. Token name: n8n. Repository access: Only select repositories، واختار `skills-gap-courses-vs-jobs`.
3. Permissions، Repository permissions: Actions = Read and write.
4. Generate token وانسخه. ماتبعتوش لحد في شات، هتحطه في n8n بس.

## 4. استورد الـ workflow
1. في n8n: القايمة (فوق على اليمين) ثم Import from file، واختار `scheduling/n8n_trigger_workflow.json` من المشروع.
2. افتح الـ node اللي اسمه "Run GitHub workflow". في Credential اختار Create new، نوعها Header Auth:
   - Name: `Authorization`
   - Value: `Bearer ` وبعدها المفتاح اللي نسخته (فيه مسافة بعد كلمة Bearer).
3. دوس Execute workflow مرة للتجربة. لازم يطلع أخضر. وبعدها في صفحة Actions في الريبو هتلاقي تشغيل جديد (لو النهارده اتحدّث قبل كده هيقف لوحده وده طبيعي).
4. فعّل الـ workflow (زرار Active أو Publish فوق على اليمين).

## مهم تعرفه
- الموعد 01:20 UTC، يعني 03:20 الفجر بتوقيت القاهرة الشتوي (04:20 صيفي). n8n بيشتغل بس لو الجهاز شغال والـ Terminal مفتوح في الوقت ده.
- لو الجهاز مطفي، مفيش مشكلة: جيت هاب بيشغّل المشروع بمواعيده.
- الـ token بيتخزن جوه n8n على جهازك. لو ضاع اعمل واحد جديد.
