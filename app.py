import os, json, re, sys
from seleniumbase import SB

USERNAME = os.getenv("USERNAME", "")
PASSWORD = os.getenv("PASSWORD", "")

def log(*a):
    print("[*]", *a, flush=True)

def click_text(sb, texts, tries=30):
    # 按页面文字找 a/button，文字最短的优先，点不上每秒重试
    if isinstance(texts, str):
        texts = [texts]
    for i in range(tries):
        for text in texts:
            hit = sb.execute_script(
                "(function(t){const es=[...document.querySelectorAll('a,button')]"
                ".filter(x=>(x.innerText||'').trim().includes(t)&&x.getBoundingClientRect().width>0&&!x.disabled)"
                ".sort((a,b)=>(a.innerText||'').trim().length-(b.innerText||'').trim().length);"
                "if(es.length){const e=es[0];const s=(e.innerText||'').trim();e.click();return s}return ''})("
                + json.dumps(text, ensure_ascii=False) + ")"
            )
            log("点击", text, bool(hit), "命中按钮", hit, "第", i + 1, "次")
            if hit:
                return True
        sb.sleep(1)
    log("点击失败", texts, "重试", tries, "次仍未点上")
    return False

def wait_text(sb, texts, secs=15):
    if isinstance(texts, str):
        texts = [texts]
    for w in range(secs):
        body = sb.get_text("body")
        for text in texts:
            if text in body:
                log("等到文字", text, "第", w + 1, "秒")
                return True
        sb.sleep(1)
    log("等了", secs, "秒没等到", texts)
    return False

def days(txt):
    m = re.search(r"到期\s*(\d+)\s*天", txt)
    return int(m.group(1)) if m else None

kwargs = dict(uc=True, headless=False, agent="desktop", locale_code="zh-CN",
              chromium_arg="--no-sandbox,--disable-dev-shm-usage,--disable-gpu")
if os.getenv("IS_PROXY", "false").lower() == "true":
    kwargs["proxy"] = os.getenv("PROXY_SERVER", "").strip() or "socks5://127.0.0.1:1080"
    log("代理", kwargs["proxy"])

with SB(**kwargs) as sb:
    # 登录：先用 COOKIE，没有/失效再账号密码
    sb.open("https://panel.host-ship.com/auth/login"); sb.sleep(3)
    ck = os.getenv("COOKIE", "")
    if ck:
        for part in ck.split(";"):
            if "=" in part:
                n, v = part.strip().split("=", 1)
                try:
                    sb.add_cookie({"name": n, "value": v, "domain": "panel.host-ship.com", "path": "/"})
                except Exception as e:
                    log("cookie", n, e)
        sb.open("https://panel.host-ship.com/"); sb.sleep(3)
        log("cookie登录", sb.get_current_url())
    if "/auth/login" in sb.get_current_url():
        for _ in range(12):
            try:
                sb.uc_gui_click_captcha()
            except Exception:
                pass
            sb.sleep(5)
            if sb.execute_script("(()=>{const b=[...document.querySelectorAll('button')].find(x=>(x.innerText||'').trim()==='登录');return !!(b&&!b.disabled)})()"):
                break
        sb.type('input[name="username"],input[type="text"],input[type="email"]', USERNAME)
        sb.type('input[type="password"]', PASSWORD)
        click_text(sb, "登录"); sb.sleep(5)
    log("登录后", sb.get_current_url())

    # 先拿当前服务器列表
    sb.open("https://panel.host-ship.com/"); sb.sleep(3)
    ids = sb.execute_script(
        "(()=>[...new Set([...document.querySelectorAll('a')].map(a=>a.href)"
        ".filter(h=>h.includes('/server/')).map(h=>h.split('/server/')[1].split('/')[0]))])()"
    )
    log("获取服务器", ids)

    for sid in ids:
        # 1 打开服务器页，记到期/剩余
        sb.open(f"https://panel.host-ship.com/server/{sid}"); sb.sleep(3)
        before = sb.get_text("body"); d0 = days(before)
        log(sid, "续期前剩余天数", d0)
        if d0 is not None and d0 >= 14:
            log(sid, "已满14天跳过"); continue
        # 2 点“续期”按钮
        if not click_text(sb, ["续期", "Renew"]):
            log(sid, "续期按钮没点上，失败退出"); sys.exit(1)
        # 3 等弹窗“续期服务器”
        if not wait_text(sb, ["续期服务器", "Renew Server"], 10):
            log(sid, "弹窗没出来，失败退出"); sys.exit(1)
        txt = sb.get_text("body"); log(sid, "弹窗尾部", txt[-400:])
        if "Maximum" in txt and "reached" in txt:
            log(sid, "已满跳过"); continue
        # 4 点弹窗“增加 3 天”（天数不固定，认“增加”）
        if not click_text(sb, ["增加", "Add", "Increase"]):
            log(sid, "增加按钮没点上，失败退出"); sys.exit(1)
        # 5 等提示“服务器已续期”或按钮变“xx 秒后可再次续期”
        ok = wait_text(sb, ["服务器已续期", "秒后可再次续期", "renewed", "Renewed"], 15)
        # 6 刷新核对天数，天数可能延迟更新，最多等 60 秒
        d1 = None
        for r in range(6):
            sb.sleep(5)
            sb.open(f"https://panel.host-ship.com/server/{sid}"); sb.sleep(3)
            body = sb.get_text("body"); d1 = days(body)
            log(sid, "刷新核对第", r + 1, "次 剩余天数", d0, "->", d1)
            if "秒后可再次续期" in body:
                ok = True; log(sid, "按钮在冷却中，续期已生效")
            if d0 is not None and d1 is not None and d1 > d0:
                ok = True; break
            if ok:
                break
        if not ok:
            log(sid, "没等到续期提示、天数也没增加，失败退出"); sys.exit(1)
        log(sid, "续期成功", d0, "->", d1)
