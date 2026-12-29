#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 按 eooce/Auto-Renew-Bothosting 的方式改: Windows runner + OS 级真实鼠标点击(pyautogui)
import os, json, re, sys, time
from seleniumbase import SB

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

USERNAME = os.getenv("USERNAME", "")
PASSWORD = os.getenv("PASSWORD", "")
COOKIE = os.getenv("COOKIE", "")
BASE = "https://panel.host-ship.com"

def log(*a):
    print("[*]", *a, flush=True)

def locate(sb, texts):
    """JS 按文字找按钮(中文优先,找不到英文),返回中心坐标和命中文字"""
    if isinstance(texts, str):
        texts = [texts]
    for text in texts:
        hit = sb.execute_script(
            "(function(t){const es=[...document.querySelectorAll('a,button,div,span,li')]"
            ".filter(x=>(((x.innerText||'').trim().includes(t))||((x.getAttribute('aria-label')||'').includes(t))||((x.getAttribute('title')||'').includes(t)))&&x.getBoundingClientRect().width>0&&!x.disabled)"
            ".sort((a,b)=>(a.innerText||'').trim().length-(b.innerText||'').trim().length);"
            "if(!es.length)return null;const e=es[0];e.scrollIntoView({block:'center'});"
            "const r=e.getBoundingClientRect();"
            "return {text:(e.innerText||'').trim(),x:r.left+r.width/2,y:r.top+r.height/2,"
            "sx:window.screenX,sy:window.screenY,ow:window.outerWidth,oh:window.outerHeight,"
            "iw:window.innerWidth,ih:window.innerHeight,dpr:window.devicePixelRatio}})("
            + json.dumps(text, ensure_ascii=False) + ")"
        )
        if hit:
            return hit
    return None

def os_click(sb, texts, tries=30):
    """OS 级真实鼠标点击; pyautogui 不可用时退回 JS 点击"""
    for i in range(tries):
        hit = locate(sb, texts)
        if hit:
            # 视口坐标 -> 屏幕坐标(按 eooce 的换算,含边框和标题栏偏移)
            x = round(hit["sx"] + (hit["ow"] - hit["iw"]) / 2 + hit["x"])
            y = round(hit["sy"] + (hit["oh"] - hit["ih"]) + hit["y"])
            try:
                import pyautogui
                pyautogui.click(x, y)
                log("真实鼠标点击", hit["text"], "屏幕坐标", x, y, "第", i + 1, "次")
            except Exception as e:
                log("pyautogui 点击失败,退回 JS 点击", e)
                sb.execute_script(
                    "(function(t){const e=[...document.querySelectorAll('a,button,div,span,li')]"
                    ".find(x=>(x.innerText||'').trim()===t);if(e)e.click()})("
                    + json.dumps(hit["text"], ensure_ascii=False) + ")"
                )
                log("JS点击", hit["text"], "第", i + 1, "次")
            return True
        log("没找到按钮", texts, "第", i + 1, "次")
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
    m = re.search(r"到期\s*(\d+)\s*天", txt) or re.search(r"(\d+)\s*days", txt, re.I)
    return int(m.group(1)) if m else None

IS_PROXY = os.getenv("IS_PROXY", "false").lower() == "true"
PROXY_SERVER = os.getenv("PROXY_SERVER", "").strip() or "socks5://127.0.0.1:1080"
kwargs = dict(uc=True, headless=False, locale_code="zh-CN")
if IS_PROXY:
    kwargs["proxy"] = PROXY_SERVER
    log("挂载代理", PROXY_SERVER)

with SB(**kwargs) as sb:
    sb.open(BASE + "/auth/login"); sb.sleep(3)
    if COOKIE:
        for part in COOKIE.split(";"):
            if "=" in part:
                n, v = part.strip().split("=", 1)
                try:
                    sb.add_cookie({"name": n, "value": v, "domain": "panel.host-ship.com", "path": "/"})
                except Exception as e:
                    log("cookie", n, e)
        sb.open(BASE + "/"); sb.sleep(3)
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
        os_click(sb, ["登录", "Login"]); sb.sleep(5)
    log("登录后", sb.get_current_url())

    # 先把网站语言改成英文
    sb.open(BASE + "/"); sb.sleep(3)
    if os_click(sb, ["语言: 中文", "中文"], tries=5):
        sb.sleep(2)
        if os_click(sb, ["English"], tries=10):
            sb.sleep(3)
            log("已切换英文,当前页面尾部", sb.get_text("body")[-300:])
        else:
            log("没找到 English 选项,保持中文继续")
    else:
        log("没找到语言切换,保持当前语言继续")

    sb.open(BASE + "/"); sb.sleep(3)
    ids = sb.execute_script(
        "(()=>[...new Set([...document.querySelectorAll('a')].map(a=>a.href)"
        ".filter(h=>h.includes('/server/')).map(h=>h.split('/server/')[1].split('/')[0]))])()"
    )
    log("获取服务器", ids)

    for sid in ids:
        sb.open(f"{BASE}/server/{sid}"); sb.sleep(3)
        d0 = days(sb.get_text("body"))
        log(sid, "续期前剩余天数", d0)
        if d0 is not None and d0 >= 14:
            log(sid, "已满14天跳过"); continue
        if not os_click(sb, ["Renew", "续期"]):
            log(sid, "续期按钮没点上，失败退出"); sys.exit(1)
        if not wait_text(sb, ["Add", "Renew Server", "续期服务器", "增加"], 10):
            log(sid, "弹窗没出来，失败退出"); sys.exit(1)
        sb.sleep(1)
        if not os_click(sb, ["Add", "Increase", "增加"]):
            log(sid, "增加按钮没点上，失败退出"); sys.exit(1)
        ok = wait_text(sb, ["服务器已续期", "秒后可再次续期", "renewed", "Renewed"], 15)
        d1 = None
        for r in range(6):
            sb.sleep(5)
            sb.open(f"{BASE}/server/{sid}"); sb.sleep(3)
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
