# Trade Plan · XAUUSD & BTCUSD

Daily or hourly trading plans, published to fixed public links through GitHub Pages.
Upload a new HTML file and every link updates itself. Pages that people already have open refresh on their own within about a minute.

แผนเทรด XAUUSD และ BTCUSD รายวันหรือรายชั่วโมง เผยแพร่ผ่าน GitHub Pages ด้วยลิงก์ถาวร
อัปโหลดไฟล์ HTML ใหม่ ลิงก์ทุกอันจะแสดงแผนล่าสุดเอง และคนที่เปิดหน้าค้างไว้จะเห็นแผนใหม่ภายในประมาณ 1 นาที

## Links to share · ลิงก์สำหรับแชร์ (LINE / Telegram)

| Page | Link |
|---|---|
| Latest XAUUSD | https://silomgoldtrade.github.io/trade-plan/xauusd/ |
| Latest BTCUSD | https://silomgoldtrade.github.io/trade-plan/btcusd/ |
| Home (both pairs + recent plans) | https://silomgoldtrade.github.io/trade-plan/ |
| Archive (every plan) | https://silomgoldtrade.github.io/trade-plan/archive/ |

These links never change. Send them once and pin them in your LINE or Telegram group.
ลิงก์ไม่เปลี่ยน ส่งครั้งเดียวแล้วปักหมุดไว้ในกลุ่มได้เลย

## Workflow · ขั้นตอน

1. **Analyze** XAUUSD / BTCUSD → export your plan as an `.html` file.
2. **Name the file** so it contains the pair: `XAUUSD_2026-12-07_0900.html`, `BTCUSD_2026-12-07_1400.html`.
   (`xau` or `gold` → XAUUSD; `btc` or `bitcoin` → BTCUSD; case does not matter.)
3. **Upload** it into the `uploads/` folder, using one of these:
   - **Browser (easiest, works on phone):** open https://github.com/Silomgoldtrade/trade-plan/upload/main/uploads, drag the file in, then press **Commit changes**.
   - **Windows:** drag the file onto `publish.bat` (needs Git for Windows and this repo cloned on your PC).
   - **Mac/Linux:** `./publish.sh XAUUSD_2026-12-07_0900.html`
4. **Done.** GitHub Actions rebuilds the site in about 1–2 minutes. The newest file for each pair becomes the page at its fixed link. Older files stay in the archive.

ขั้นตอนภาษาไทย:
1. วิเคราะห์ → export แผนเป็นไฟล์ `.html`
2. ตั้งชื่อไฟล์ให้มีชื่อคู่เงิน เช่น `XAUUSD_2026-12-07_0900.html`
3. อัปโหลดเข้าโฟลเดอร์ `uploads/` (ง่ายที่สุด: เปิดลิงก์อัปโหลดด้านบนในเบราว์เซอร์ ลากไฟล์ใส่ แล้วกด **Commit changes**)
4. รอประมาณ 1–2 นาที ลิงก์จะแสดงแผนใหม่เอง

## View-only protection · การป้องกันแบบดูอย่างเดียว

Every published plan gets: right-click, text selection, copy, drag, Ctrl/Cmd+S/P/U/C blocked; printing shows a blank page; `noindex` so search engines skip it.

**Limit:** this is a public web page, so anyone determined (screenshots, browser dev tools) can still save it. The protection stops casual copying and downloading. It cannot make a public page impossible to save. Don't put anything in a plan that you would not want copied.

**ข้อจำกัด:** เป็นหน้าเว็บสาธารณะ คนที่ตั้งใจจริง (แคปหน้าจอ หรือใช้ dev tools) ยังบันทึกได้ การป้องกันนี้กันการคัดลอก/ดาวน์โหลดทั่วไปเท่านั้น

## One-time setup · ตั้งค่าครั้งแรก

1. **Make the repo public:** Settings → General → Danger Zone → Change visibility → Public.
   (GitHub Pages on the free plan needs a public repo.)
2. **Turn on Pages:** Settings → Pages → Build and deployment → Source: **GitHub Actions**.
3. **Run it once:** Actions → *Publish trading plans* → **Run workflow** (or just upload a file).
4. The sample files in `uploads/` are removed automatically 3 days after your first real upload of each pair.

## Auto-cleanup · ลบไฟล์เก่าอัตโนมัติ

Every day at 00:17 Bangkok time (and on every upload), plans in `uploads/` that were uploaded more than **3 days** ago are deleted automatically.
The newest plan of each pair is **always kept**, so the XAUUSD/BTCUSD links never go blank (for example over a weekend).
To change the number of days, edit `KEEP_DAYS` in `.github/workflows/publish.yml`.

ทุกวันเวลา 00:17 น. (และทุกครั้งที่อัปโหลด) ไฟล์ใน `uploads/` ที่อัปโหลดมานานกว่า **3 วัน** จะถูกลบเอง
แต่แผนล่าสุดของแต่ละคู่จะ**ถูกเก็บไว้เสมอ** ลิงก์จึงไม่ว่างเปล่า

Note: deleted files disappear from the site and the folder, but they remain in the repository's git history.

## How it works

```
uploads/*.html ──push──▶ GitHub Action ──▶ scripts/build.py ──▶ GitHub Pages
                                             ├─ /xauusd/        newest XAUUSD file
                                             ├─ /btcusd/        newest BTCUSD file
                                             ├─ /archive/...    every file
                                             └─ /version.json   open pages poll this every 60 s
```

"Newest" means the file most recently committed to `uploads/`. Uploading an older file name again counts as newest.
GitHub Pages can cache pages for up to 10 minutes; the auto-refresh adds a cache-busting `?v=` so viewers get the new plan right away.

Test locally: `python3 scripts/build.py && python3 -m http.server -d _site`, then open http://localhost:8000.

---
For information only. Not financial advice.
