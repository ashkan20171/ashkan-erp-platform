"""Persian calendar and locale formatting helpers (no third-party dependency)."""
from datetime import date, datetime

_BREAKS = [-61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210,
           1635, 2060, 2097, 2192, 2262, 2324, 2394, 2456, 3178]


def _jal_cal(jy):
    gy = jy + 621
    leap_j = -14
    jp = _BREAKS[0]
    jump = 0
    for jm in _BREAKS[1:]:
        jump = jm - jp
        if jy < jm:
            break
        leap_j += (jump // 33) * 8 + (jump % 33) // 4
        jp = jm
    n = jy - jp
    leap_j += (n // 33) * 8 + ((n % 33) + 3) // 4
    if jump % 33 == 4 and jump - n == 4:
        leap_j += 1
    leap_g = gy // 4 - ((gy // 100 + 1) * 3 // 4) - 150
    march = 20 + leap_j - leap_g
    if jump - n < 6:
        n = n - jump + ((jump + 4) // 33) * 33
    leap = (((n + 1) % 33) - 1) % 4
    if leap == -1:
        leap = 4
    return gy, march, leap


def jalali_to_gregorian(jy, jm, jd):
    jy, jm, jd = int(jy), int(jm), int(jd)
    if not 1 <= jm <= 12 or jd < 1 or jd > (31 if jm <= 6 else 30 if jm <= 11 else 30):
        raise ValueError("تاریخ شمسی نامعتبر است.")
    gy, march, _ = _jal_cal(jy)
    days = (jm - 1) * 31 if jm <= 7 else 186 + (jm - 7) * 30
    days += jd - 1
    return date.fromordinal(date(gy, 3, march).toordinal() + days)


def gregorian_to_jalali(g_date):
    if isinstance(g_date, datetime):
        g_date = g_date.date()
    gy, gm, gd = g_date.year, g_date.month, g_date.day
    g_days = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + 365 * gy + (gy2 + 3)//4 - (gy2 + 99)//100 + (gy2 + 399)//400 + gd + g_days[gm-1]
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1)//365
        days = (days - 1) % 365
    if days < 186:
        jm = 1 + days//31
        jd = 1 + days%31
    else:
        jm = 7 + (days - 186)//30
        jd = 1 + (days - 186)%30
    return jy, jm, jd


def format_jalali(value, separator="/"):
    if isinstance(value, str):
        value = datetime.fromisoformat(value).date()
    jy, jm, jd = gregorian_to_jalali(value)
    return f"{jy:04d}{separator}{jm:02d}{separator}{jd:02d}"


def parse_local_date(value, calendar="jalali"):
    value = (value or "").strip().replace("-", "/")
    parts = value.split("/")
    if len(parts) != 3:
        raise ValueError("تاریخ باید به صورت YYYY/MM/DD باشد.")
    y, m, d = map(int, parts)
    if calendar.lower() in ("jalali", "persian", "fa", "شمسی"):
        return jalali_to_gregorian(y, m, d)
    return date(y, m, d)


def format_money(amount, currency="IRR", persian_digits=True):
    amount = int(amount or 0)
    suffix = "ریال" if currency.upper() == "IRR" else "تومان" if currency.upper() == "IRT" else currency.upper()
    result = f"{amount:,} {suffix}"
    if persian_digits:
        result = result.translate(str.maketrans("0123456789,", "۰۱۲۳۴۵۶۷۸۹٬"))
    return result


def localize_digits(value):
    return str(value).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
