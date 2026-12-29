import os, json, re, sys
from seleniumbase import SB

USERNAME = os.getenv("USERNAME", "")
PASSWORD = os.getenv("PASSWORD", "")

def log(*a):
    print("[*]", *a, flush=True)

def click_text(sb, texts, tries=30):
    # 定位真实交互按钮，滚动到视口内后用操作系统鼠标点击
    if isinstance(texts, str):
        texts = [texts]
    for i in range(tries):
        for text in texts:
            target = sb.execute_script(
                """
                (function(t) {
                const visible = e => {
                    const r = e.getBoundingClientRect();
                    const s = getComputedStyle(e);
                    return r.width > 0 && r.height > 0 &&
                        s.display !== 'none' && s.visibility !== 'hidden' &&
                        !e.disabled && e.getAttribute('aria-disabled') !== 'true';
                };
                const all = [...document.querySelectorAll(
                    'button,a,[role="button"],input[type="button"],input[type="submit"]'
                )].filter(e => visible(e) &&
                    ((e.innerText || e.value || '').trim().includes(t)));
                all.sort((a,b) =>
                    (a.innerText || a.value || '').trim().length -
                    (b.innerText || b.value || '').trim().length
                );
                if (!all.length) return null;
                const e = all[0];
                e.scrollIntoView({block:'center', inline:'center', behavior:'instant'});
                const r = e.getBoundingClientRect();
                const x = Math.round(window.screenX +
                    (window.outerWidth - window.innerWidth) / 2 + r.left + r.width / 2);
                const y = Math.round(window.screenY +
                    (window.outerHeight - window.innerHeight) + r.top + r.height / 2);
                return {text:(e.innerText || e.value || '').trim(), x:x, y:y,
                        left:Math.round(r.left), top:Math.round(r.top),
                        width:Math.round(r.width), height:Math.round(r.height)};
                })(PLACEHOLDER);
                """.replace("PLACEHOLDER", json.dumps(text, ensure_ascii=False))
            )
            if not target:
                log("未找到可见按钮", text, "第", i + 1, "次")
                continue
            log("准备真实鼠标点击", text, target)
            try:
                sb.uc_gui_click_x_y(target["x"], target["y"])
                log("真实鼠标点击已执行", text, "屏幕坐标", target["x"], target["y"])
                return True
            except Exception as e:
                log("真实鼠标点击异常", text, repr(e))
        sb.sleep(1)
    log("点击失败", texts, "重试", tries, "次仍未点上")
    return False

def click_increase_from_screenshot(sb, tries=10):
    # 只依据弹窗截图 OCR 定位“增加”，不依赖具体天数或 DOM 按钮文字。
    import pytesseract
    from pytesseract import Output
    os.makedirs("artifacts", exist_ok=True)
    for attempt in range(tries):
        shot = f"artifacts/increase_before_{attempt + 1}.png"
        try:
            sb.save_screenshot(shot)
        except Exception as e:
            log("截图失败", shot, repr(e))
            sb.sleep(1)
            continue
        if not os.path.isfile(shot) or os.path.getsize(shot) == 0:
            log("截图文件不存在或为空", shot)
            sb.sleep(1)
            continue
        try:
            data = pytesseract.image_to_data(shot, lang="chi_sim+eng", output_type=Output.DICT, config="--psm 11")
        except Exception as e:
            log("截图 OCR 失败", repr(e))
            raise
        matches = []
        # 中文 OCR 有时会把“增”“加”拆成相邻两个词，合并同一行相邻识别框再匹配。
        tokens = []
        for i, raw in enumerate(data.get("text", [])):
            word = (raw or "").strip().replace(" ", "")
            if not word:
                continue
            try:
                confidence = float(data["conf"][i])
            except Exception:
                confidence = -1
            tokens.append((i, word, confidence, int(data["left"][i]), int(data["top"][i]), int(data["width"][i]), int(data["height"][i])))
        candidates = []
        for token in tokens:
            candidates.append([token])
        for j in range(len(tokens) - 1):
            a, b = tokens[j], tokens[j + 1]
            same_line = all(data[k][a[0]] == data[k][b[0]] for k in ("block_num", "par_num", "line_num"))
            gap = b[3] - (a[3] + a[5])
            if same_line and 0 <= gap <= max(a[6], b[6]) * 2:
                candidates.append([a, b])
        for group in candidates:
            word = "".join(t[1] for t in group)
            confidence = min(t[2] for t in group)
            if "增加" in word and confidence >= 20:
                x = min(t[3] for t in group); y = min(t[4] for t in group)
                right = max(t[3] + t[5] for t in group); bottom = max(t[4] + t[6] for t in group)
                matches.append((confidence, x, y, right - x, bottom - y, word))
        if not matches:
            log("截图中暂未识别到‘增加’，第", attempt + 1, "次；截图", shot)
            sb.sleep(1)
            continue
        # 取 OCR 置信度最高的“增加”文字中心点；按钮文案中的天数不参与匹配。
        confidence, x, y, w, h, word = max(matches, key=lambda item: item[0])
        metrics = sb.execute_script("return {sx:window.screenX, sy:window.screenY, ow:window.outerWidth, oh:window.outerHeight, iw:window.innerWidth, ih:window.innerHeight}")
        scale_x = metrics["iw"] / max(1, sb.execute_script("return document.documentElement.clientWidth"))
        scale_y = metrics["ih"] / max(1, sb.execute_script("return document.documentElement.clientHeight"))
        # SeleniumBase 截图为浏览器视口；映射到 Xvfb 屏幕坐标。
        cx = (x + w / 2) * scale_x
        cy = (y + h / 2) * scale_y
        screen_x = round(metrics["sx"] + (metrics["ow"] - metrics["iw"]) / 2 + cx)
        screen_y = round(metrics["sy"] + (metrics["oh"] - metrics["ih"]) + cy)
        log("截图 OCR 命中", repr(word), "置信度", confidence, "截图框", (x, y, w, h), "系统屏幕坐标", (screen_x, screen_y))
        try:
            sb.uc_gui_click_x_y(screen_x, screen_y)
            log("已按截图识别坐标执行鼠标点击‘增加’")
            sb.sleep(2)
            sb.save_screenshot("artifacts/increase_after_click.png")
            return True
        except Exception as e:
            log("截图坐标点击异常", repr(e))
            sb.sleep(1)
    log("截图 OCR 多次未能定位并点击‘增加’")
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
        # 4 截图 OCR 识别“增加”文字并按识别坐标真实鼠标点击，天数不固定
        if not click_increase_from_screenshot(sb):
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
