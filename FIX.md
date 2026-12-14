# Bismillahir Rohmanir Rohiym

# FIX.md — repair what fails in real Telegram, then finish (debug first, guess never)

Read FINISH.md first. This file is NEWER and wins where they differ. Sections 0 and 4 of FINISH.md (autonomy, honesty, evidence, technical rules) apply here unchanged.

## 1. What I saw in real Telegram (all of this is broken today)

- R1. A normal user (not owner, teacher or admin), on another phone, sends /start: nothing works. Owner and admins do work.
- R2. Admin or owner opens "Foydalanuvchi ko'rinishi" and taps Kabinit, Reyting, Taklif havolasi (and the others): nothing happens.
- R3. A normal user taps Reyting or anything channel-related: nothing happens.
- R4. "Bot tahrirlash": changing emojis, texts or anything else does not work or does not save.
- R5. The bot is already an admin of the channel @satuzbekistan. Every user EXCEPT owner, teacher and admins must be asked to join the channel before anything else works.
- R6. Greetings and the main sections must be much more beautiful (names, emojis, texts).
- R7. Each time something was "fixed", another error appeared. This must stop.

You have claimed fixes before and they failed. A fix counts only when a test reproduces the bug first, fails, and then passes after the fix.

## 2. Step 0 — make sure you test the code that is really running

1. List running Python processes started from this folder (PowerShell: `Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'python' -and $_.CommandLine -match '-m bot|run.py' }`). Stop every old copy of the bot. An old process keeps old code alive and a second copy raises TelegramConflictError. Run exactly ONE copy from now on.
2. `git status`, `git log --oneline -15`. Commit or stash stray work. Read STATUS.md/PROGRESS.md and FINISH.md.
3. Run compileall, ruff, pytest -q, `python -m bot --selfcheck`. Print results.

## 3. Observability FIRST (nothing may fail silently any more)

Build this before touching any bug:
1. `TraceMiddleware`, OUTERMOST. For every update log one line to `logs/trace.log` (rotating, UTF-8): time, update type, user id, role, text or callback_data (cut at 60 chars), FSM state, then the outcome: the handler name, or `UNHANDLED`, or `DROPPED by <filter/middleware name>: <reason>`, plus duration. Exceptions: full traceback.
2. Rule: NO update may end without either an outgoing bot call or a logged `DROPPED` reason. Search every filter, middleware and handler for early `return`, `return False` and `except: pass` and make each one log its reason. Silent drops are the prime suspect.
3. Error middleware: log the traceback, answer the user "Kechirasiz, xatolik yuz berdi. Qayta urinib ko'ring 🙏", and message the OWNER at most once per 10 minutes per distinct error: "⚠️ <b>Xatolik</b>\n<code>{ExceptionType}: {message}</code>\nJoy: {handler}" (never include a token or the .env).
4. `/debug` (owner only, silent for everyone else): sends the last 25 trace lines as a `<pre>` block. `/whoami` (staff only): role, verified, subscribed, FSM state, screen_state.

## 4. Reproduce first (tests that FAIL before any fix)

Use qa/fake_telegram.py. Create these fake users (none of the IDs may equal ABDULLOH_ID, USTOZ_ID or an admin): `U_new` (no DB row), `U_unsub` (row exists, not subscribed), `U_unverified`, `U_noname` (verified, no full name), `U_ok` (fully registered), plus `T` (teacher), `A` (admin), `O` (owner). The fake session must answer `get_chat_member` per scenario (member / left / error) for the channel.
Write `qa/test_matrix.py`:
- M1. `U_new` sends /start: expect greeting, then the subscription gate with a URL button for the channel and [✅ Tasdiqlash].
- M2. `U_new` taps any menu text before finishing registration: expect the NEXT unfinished gate, never silence.
- M3. Each of the 8 user buttons x each of `U_ok`, `T-in-user-view`, `A-in-user-view`, `O-in-user-view`: expect ONE new real screen (not the "Menyudan tanlang 👇" fallback), a deleted tapped message and a deleted previous screen. Iterate over the keyboard registry, so a new button is tested automatically.
- M4. Feed every inline button (callback_data) that each screen produces: expect an answer or an edit, never silence or a traceback.
- M5. `U_ok` leaves the channel (`get_chat_member` -> left): the next tap shows the gate again and the keyboard is removed. The channel check raising an error: the user sees "⏳ Obuna tekshiruvi vaqtincha ishlamayapti", admins are notified once, nothing is silent.
- M6. Owner editor: for each of windows 1-5, perform the real edit and assert the user side changes (section 7).
- M7. Import test: import every module under `bot/`; and assert every file in `bot/handlers/` is included in the router tree (find orphan routers).
Run it. It WILL fail. Print the failures. These are your bugs.

## 5. Root cause (investigate every hypothesis, report evidence for each)

For each, write CONFIRMED or RULED OUT with file:line and proof from the traces/tests:
- H1. A filter (SubscribedFilter, VerifiedFilter, a role filter) returns False for non-staff and the fallback router swallows or DELETES the message (even /start).
- H2. Menu handlers are bound to AdminFilter or to `role == USER`, so staff in user view and some users match nothing.
- H3. `upsert_user` fails for a new user (NOT NULL column without a default, missing `created_at`, a None username) and the Error middleware hides it. Staff work because their rows were created at startup.
- H4. The subscription check raises (wrong chat id format, channel not in the DB, the bot lacks rights) and the exception is swallowed.
- H5. RateLimit, Ban or AntiFlood drops the first messages, or AntiFlood deletes them.
- H6. /start with no code, with an invalid code, or with a base64 code crashes referral parsing.
- H7. FSM state is not cleared and keeps swallowing text; a menu tap is handled by a wizard instead of the menu router; router order is wrong.
- H8. Handler or router files exist but are not included in the router tree; duplicate handlers shadow each other.
- H9. Menu text matching depends on the exact emoji or apostrophe (Sovg'alar vs Sovg‘alar), so taps do not match after label changes.
- H10. An old bot process was still running (Step 0).
- H11. Owner editor handlers exist only as placeholders ("Tez orada") or wizards are not wired to the registries.
Fix ROOT causes only. No workaround layers.

## 6. Contract fixes (implement exactly)

### 6.1 One GateService (used by /start and by EVERY user menu tap and callback)
`GateService.resolve(user_id) -> next_gate | None`: staff (owner, teacher, admins) -> None always. Otherwise in this order: (1) subscription, (2) captcha, (3) name. A user who taps any button without finishing registration is guided to the next unfinished gate in the same gate message; no screen is shown before `resolve()` returns None. `EnsureUserMiddleware` creates the DB row with safe defaults on the very first update of any user.
### 6.2 Subscription (everyone except staff)
- Channels come from the DB table `channels`, seeded with SEED_CHANNEL (@satuzbekistan). Accept @username and numeric -100… ids. Public channel URL button: `https://t.me/<username>`; private: a stored invite link (`create_chat_invite_link`).
- Subscribed means `get_chat_member` status in {member, administrator, creator} or {restricted with is_member=True}. left/kicked = not subscribed.
- Cache 60 s per (user, channel); [✅ Tasdiqlash] bypasses the cache.
- Gate text: "📣 <b>Kanalimizga a'zo bo'ling</b>\n\n<blockquote>Botdan to'liq foydalanish uchun quyidagi kanalga a'zo bo'ling, so'ng «✅ Tasdiqlash» tugmasini bosing.</blockquote>\n<i>A'zolik tekshiriladi, shuning uchun kanaldan chiqib ketmang 🙏</i>" Buttons: "📣 {title}" per channel (2 per row) + [✅ Tasdiqlash]. Not joined: alert "Hali a'zo bo'lmadingiz".
- Errors while checking: fail closed but visibly (M5), notify admins once.
- `python -m bot --selfcheck --online` must call `get_chat_member` for the bot itself and for ABDULLOH_ID in every channel and print the statuses: the bot must be `administrator`.
### 6.3 Screens are role-agnostic
`render_<screen>(user_id)` functions know nothing about roles. Menu handlers are registered for the keys with `MenuButtonFilter` and no role filter. Role only decides which keyboard is attached. Staff in user view are not gated but see exactly what students see.
### 6.4 Menu matching
Normalize incoming text: strip emoji and spaces, casefold, map ' ʻ ‘ ’ ` to one apostrophe, then compare with the normalized current label of each key (also the default label, so an old keyboard on the phone still works).

## 7. "Bot tahrirlash" must really work (do this before the cosmetic work)

Implement FINISH.md 3.7 windows 1-5 completely, wired to the real registries, and prove the user side changes in tests (M6):
- W1 Premium emoji: owner sends a premium emoji for slot `menu.rating` -> saved (id + fallback) -> the next `/menu` or keyboard refresh shows it as the button icon with the text without the emoji; the rating screen header uses `<tg-emoji>`; a rejected id falls back without an exception. "Shuni guruhdagi bo'sh slotlarga ham qo'yish" works.
- W2 Salomlashuv: edit the USER day greeting -> a new `U_new` /start shows the new text; undo restores the old one.
- W3 Matnlar: edit key `join.promo` -> Loyihada qatnashish shows it; invalid HTML is rejected with nothing saved.
- W4 Tugmalar: rename `rating` to "🏆 Top reyting" -> the keyboard and matching use it; hide a button; move a button; add a custom URL button.
- W5 Parametrlar: set REF_POINTS=3 -> the next referral gives 3.
Owner text input must use `message.html_text` and must never be swallowed by the menu router, and a menu tap must cancel it. Windows 6-12: after section 8, per FINISH.md.

## 8. Beauty pass (final names, emojis, texts; all editable in Bot tahrirlash)

Style: one emoji per line, `<blockquote>` bodies, `<i>` hints, no walls of text, warm formal "siz" tone.
### 8.1 Main sections (labels are registry defaults; keys do not change)
- Owner root ("🏠 Asosiy bo'lim") keyboard: row 1 `o_admin` "🛡 Admin paneli" | `o_userview` "👁 Foydalanuvchi ko'rinishi"; row 2 `o_editor` "🎨 Bot tahrirlash". Placeholder "Asosiy bo'lim 👇".
- Staff panel: last row `a_userview` "👁 Foydalanuvchi ko'rinishi"; the owner sees `o_home` "🏠 Asosiy bo'lim" as the last row of the panel and of the user view; teacher/admin user view return row `back_panel` "🛡 Admin paneliga qaytish".
- Owner root card (the anchor message): "🏠 <b>Asosiy bo'lim</b>\n<blockquote>👑 Hazrat, bu yerdan botni to'liq boshqarasiz:\n\n🛡 <b>Admin paneli</b> — o'quvchilar, sovg'alar, reklama\n👁 <b>Foydalanuvchi ko'rinishi</b> — bot o'quvchilarga qanday ko'rinadi\n🎨 <b>Bot tahrirlash</b> — matn, emoji, tugma va sozlamalar</blockquote>\n<i>Bo'limni pastdagi menyudan tanlang 👇</i>"
- Staff panel entry card title "🛡 <b>Admin paneli</b>" (FINISH.md 3.6 body). User view card: "👁 <b>Foydalanuvchi ko'rinishi</b>\n<blockquote>Shunday ko'rinadi o'quvchilaringizga. Barcha bo'limlar ishlaydi, sinab ko'ring.</blockquote>".
- Bot tahrirlash card: "🎨 <b>Bot tahrirlash</b>" + stats + tip, and the grid: ✨ Premium emoji · 👋 Salomlashuv · 📝 Matnlar · 🎛 Tugmalar · ⚙️ Parametrlar · 🔀 Oqim · 🧪 Ko'rib chiqish · 🕘 Tarix · 📣 Broadcast+ · 📦 Tizim · 📊 Analitika · 🔎 Qidirish (2 per row).
### 8.2 Greetings (defaults; owner-editable; all times Asia/Tashkent)
Body for students: `<blockquote>✨ <b>SAT Uzbekistan</b> oilasiga xush kelibsiz!\n📚 Bilim oling\n🤝 Do'stlaringizni taklif qiling\n🎁 Qimmatbaho sovg'alarni yutib oling</blockquote>\n<i>Boshlash uchun pastdagi qadamlarni bajaring 👇</i>`
- USER 05-11: "☀️ <b>Xayrli tong, {ism}!</b>\nBugun yangi bilim sari bir qadam tashlaymiz.\n\n" + body
- USER 11-17: "🌤 <b>Assalomu alaykum, {ism}!</b>\n\n" + body
- USER 17-22: "🌆 <b>Xayrli kech, {ism}!</b>\nKun yakunida ham bilim uchun vaqt topdingiz.\n\n" + body
- USER 22-05: "🌙 <b>Xayrli tun, {ism}!</b>\nKech bo'lsa ham maqsad sari harakat qilayotganingiz qadrli.\n\n" + body
- TEACHER: "🌿 <b>Assalomu alaykum, ustoz!</b>\n\n<blockquote>🎓 Sizni ko'rib xursandmiz.\n👥 O'quvchilaringiz sizni kutmoqda.\n🛡 Boshqaruv paneli tayyor.</blockquote>"
- ADMIN: "🤝 <b>Xush kelibsiz, {ism}!</b>\n\n<blockquote>🛡 Siz botning admini sifatida kirdingiz.\n📊 Bugun ham o'quvchilarimiz uchun birgalikda ishlaymiz.</blockquote>"
- OWNER: "👑 <b>Xush kelibsiz, Hazrat!</b>\n\n<blockquote>⚙️ Bot sizning ixtiyoringizda.\n🎨 Har bir matn, emoji va tugmani o'zingiz tahrirlay olasiz.\n✅ Tizim tayyor.</blockquote>"
- Holidays as in FINISH.md 3.5, written in the same style.
### 8.3 Gate and finish texts
- Captcha: "🤖 <b>Robot emasligingizni tasdiqlang</b>\n<blockquote>{savol}</blockquote>"
- Name: "👤 <b>Ism va familiyangizni kiriting</b>\n<blockquote>Masalan: Ali Valiyev</blockquote>\n<i>Faqat harflar, kamida 2 ta so'z</i>"
- Anchor after registration: "🎉 <b>Tabriklaymiz, {ism}!</b>\n\nRo'yxatdan muvaffaqiyatli o'tdingiz. Pastdagi menyudan kerakli bo'limni tanlang 👇"
Upgrade every other default text to the same standard (headers with emoji, blockquote body, italic hint).

## 9. Regression discipline (this ends R7)

- Golden files: commit the output of `qa/dump_screens.py` as `qa/golden/*.txt`; a test compares the live output to them, and a change needs a deliberate update plus a mention in the commit message.
- Before EVERY commit run: compileall, ruff, the full pytest, `--selfcheck`, `qa/smoke_boot.py`. If any older test fails after your change, fix that first. Never commit red.
- `test_matrix.py` stays in the suite forever: any new button or screen is covered automatically.

## 10. Order of work

F1 Step 0 + observability (section 3) -> F2 matrix tests failing (section 4) -> F3 root-cause report (section 5) -> F4 GateService, subscription, role-agnostic screens, matching (section 6), matrix green -> F5 Bot tahrirlash windows 1-5 (section 7) -> F6 beauty pass (section 8) -> F7 windows 6-12 and the remaining blocks of FINISH.md -> F8 final: golden files, `--selfcheck --online`, smoke run, HANDOVER.md.
Commit after every step: `git commit -m "F<n>: ..."`.

## 11. Final report (print it and save it as HANDOVER.md)

1. ROOT CAUSE REPORT: for R1-R4 the exact cause, file:line, the fix commit, and the test that proves it.
2. Full output of ruff, pytest -q, `--selfcheck --online` (including the channel statuses), the smoke run, and `qa/dump_screens.py`.
3. Windows run instructions (`start.bat`) and the remaining `.env` items.
4. My manual test list, at most 10 steps: another phone /start -> channel gate -> join -> captcha -> name -> menu; tap all 8 buttons; admin: user view and tap all 8; owner: Bot tahrirlash, change an emoji, a greeting and a button label and see the change on the other phone.
5. Anything still not built or BLOCKED, stated plainly.
Do not claim anything you did not run. Start now.
