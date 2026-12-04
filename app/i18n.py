T={
"fa":{"app_title":"AshkanERP","login":"ورود به سامانه","username":"نام کاربری","password":"رمز عبور","login_btn":"ورود",
"invalid_login":"نام کاربری یا رمز عبور نادرست است.","dashboard":"داشبورد","users":"کاربران","roles":"نقش‌ها و دسترسی‌ها",
"audit":"گزارش فعالیت‌ها","settings":"تنظیمات","logout":"خروج","language":"زبان","theme":"پوسته","organization":"سازمان",
"finance":"مالی و حسابداری","accounts":"سرفصل حساب‌ها","journal":"اسناد حسابداری","cash":"صندوق","banks":"بانک‌ها",
"company_code":"کد شرکت","company_name":"نام شرکت","add":"افزودن","admin_demo":"حساب آزمایشی: admin / Admin@123"},
"en":{"app_title":"AshkanERP","login":"Sign in","username":"Username","password":"Password","login_btn":"Sign in",
"invalid_login":"Invalid username or password.","dashboard":"Dashboard","users":"Users","roles":"Roles & Permissions",
"audit":"Audit Log","settings":"Settings","logout":"Logout","language":"Language","theme":"Theme","organization":"Organization",
"finance":"Finance & Accounting","accounts":"Chart of Accounts","journal":"Journal Entries","cash":"Cash","banks":"Banks",
"company_code":"Company code","company_name":"Company name","add":"Add","admin_demo":"Demo account: admin / Admin@123"}}
def tr(k,lang="fa"): return T[lang].get(k,k)
