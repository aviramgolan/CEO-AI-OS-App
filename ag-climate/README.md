# AG CLIMATE: בדיקת התכנות של שליטה מקומית (POC)

סטטוס: **שלב מחקר הושלם. אין עדיין תקשורת מאומתת עם מזגן פיזי.**
תאריך: 2026-12-05

> המאגר הזה ציבורי (public). אסור להעלות אליו כתובות IP, כתובות MAC, מספרים סידוריים, סיסמאות MELCloud או קבצי תוצאות. התיקייה `ag-climate/poc/results/` חסומה ב-`.gitignore`.

## 1. האם קיים פרויקט AG CLIMATE?
נבדק: לא נמצא. אין מאגר עם השם הזה ב-GitHub, וחיפוש קוד בכל המאגרים (mitsubishi, melcloud, climate, eden) לא החזיר דבר. מאגר זה (`CEO-AI-OS-App`) היה ריק. הפרויקט מתחיל כאן, בתיקייה `ag-climate/`.

## 2. תאימות הספריות ל-MAC-567IF-E

| ספרייה | פרוטוקול | מתאמים שמוזכרים | MAC-567IF-E | מצב תחזוקה |
|---|---|---|---|---|
| pymitsubishi / homeassistant-mitsubishi | HTTP מקומי עם הצפנה (`/smart`) | MAC-577IF-2E, MAC-587 (דיווח). MAC-597 "לא עובד" | **לא מוזכר. NOT VERIFIED** | פעיל, ספריית Python עצמאית ב-PyPI |
| scottyphillips/echonetlite_homeassistant | ECHONET Lite, UDP 3610 | MAC-568/577/578/587/588/600/900 | **לא ברשימה. NOT VERIFIED** | מצב תחזוקה בלבד |
| Adam-Langley/ha-mitsubishi-msz | HTTP פורט 80 לא מאומת, מסגרות CN105 | MAC-559IF-E בלבד | **לא מוזכר. NOT VERIFIED** | פרויקט חדש וקטן (8 commits) |

## 3. פרוטוקולים, קושחה ומגבלות אזוריות
- **עובדה:** המדריך הרשמי של MAC-567IF-E מתאר אותו כמתאם MELCloud שדורש חיבור אינטרנט קבוע. אין בו תיעוד של API מקומי.
- **הערכה (מבוססת על דיווחי קהילה, לא רשמי):** MAC-567IF-E הוא מתאם אירופי ממשפחת MELCloud. הספריות המקומיות נבנו למשפחת MAC-568/577/587, שנמכרה בעיקר באוסטרליה וניו זילנד (MELView). משתמש אחד שבדק דיווח שה-567 לא חושף ECHONET Lite, ומשתמש אחר שהצליח עם 568 לא הצליח עם 567.
- **קושחה:** אף אחד מהמאגרים לא מציין דרישת קושחה. NOT VERIFIED.
- **אזור:** ECHONET Lite מופעל במפעל רק ביפן ואוסטרליה/ניו זילנד. בדגמים אחרים קיים "פתח נסתר" להפעלה, אבל הוא דורש פקודת POST למתאם. זה שינוי הגדרות, ולכן לא נוסה ולא ינוסה בלי אישור מפורש.

**מסקנה כנה:** הסיכוי שה-MAC-567IF-E יענה מקומית נמוך. רק בדיקה על מתאם אמיתי תכריע.

## 4. למה הבדיקה המקומית לא בוצעה עדיין
הסשן הזה רץ בענן, לא ברשת הביתית. אין לו גישה למזגנים, וזה לא ניתן לעקיפה. לא חובר מחשב Mac לסשן (Remote Control). לכן שלבים 4 עד 8 מחכים להרצה על ה-Mac שלך.

## 5. מה מריצים (קריאה בלבד)
הקובץ `poc/probe_readonly.py` משתמש רק בספריות שמגיעות עם Python, אין מה להתקין. מה הוא עושה:
- קורא את טבלת ה-ARP (פסיבי לגמרי).
- שולח שאילתת גילוי ECHONET Lite מסוג Get בלבד.
- בודק אם פורט 80 פתוח, ושולח בקשות GET בלבד ל-`/` ול-`/unitinfo`.
- **לא** שולח POST, **לא** שולח פקודות שליטה, **לא** נוגע ב-MELCloud.

```bash
cd ag-climate/poc
python3 probe_readonly.py discover
python3 probe_readonly.py probe <IP של מתאם אחד>
```
הפרטים לזיהוי כל מתאם: כתובת ה-MAC מודפסת על מדבקת המתאם, ומופיעה גם ברשימת ה-DHCP של הראוטר.

## 6. MELCloud כגיבוי
- **עובדה:** MELCloud כבר עובד אצלך. אפשר לקרוא ממנו טמפרטורה, מצב ופעולה, ולשלוט דרכו (כך עושה האינטגרציה הרשמית של Home Assistant).
- **חסרונות:** תלות בענן ובאינטרנט. ה-API לא מתועד רשמית. מגבלות קצב קריאה. השהיה של שניות עד דקות. מיצובישי מעבירה משתמשים ל-MELCloud Home, ולא נבדק אם ה-API הישן ימשיך לעבוד. NOT VERIFIED.
- הסיסמה תישמר רק בקובץ `.env` מקומי, לעולם לא בקוד.

## 7. המלצה לארכיטקטורה (לבדיקה מחדש אחרי הבדיקה על מתאם אמיתי)
1. **אם מתאם עונה מקומית:** שירות Python קטן על מחשב בבית שמדבר מקומית עם 6 המזגנים. MELCloud נשאר פעיל במקביל כגיבוי.
2. **אם לא (התרחיש הסביר):** MELCloud כערוץ הראשי דרך ספריית Python (`pymelcloud`), עם שכבה קטנה שלך מעליו. זו הדרך הפשוטה והזולה ביותר בלי לקנות חומרה.
3. האפשרות שנשללה כרגע: כרטיס ESP32 בחיבור CN105. היא דורשת רכישת חומרה וחיבור פיזי ליחידה הפנימית.

## מקורות
- https://github.com/pymitsubishi/homeassistant-mitsubishi
- https://github.com/pymitsubishi/pymitsubishi
- https://github.com/scottyphillips/echonetlite_homeassistant
- https://github.com/Adam-Langley/ha-mitsubishi-msz
- https://github.com/reihlinstinct/mitsubishi-echonet
- https://community.hubitat.com/t/anyone-using-mitsubishi-wifi-controllers-apps-melcloud-in-europe/45757/150
- https://community.home-assistant.io/t/mitsubishi-aircon/37454
- https://www.manualslib.com/manual/3878506/Mitsubishi-Electric-Mac-567if.html
