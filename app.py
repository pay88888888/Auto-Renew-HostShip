import os,json,re,sys
from seleniumbase import SB
USERNAME=os.getenv("USERNAME","");PASSWORD=os.getenv("PASSWORD","")
def log(*a):print("[*]",*a,flush=True)
def click(sb,texts,tries=30):
 if isinstance(texts,str):texts=[texts]
 for i in range(tries):
  for text in texts:
   hit=sb.execute_script("(function(t){const es=[...document.querySelectorAll('a,button')].filter(x=>(x.innerText||'').trim().includes(t)&&x.getBoundingClientRect().width>0&&!x.disabled).sort((a,b)=>(a.innerText||'').trim().length-(b.innerText||'').trim().length);if(es.length){const e=es[0];const s=(e.innerText||'').trim();e.scrollIntoView({block:'center'});return s}return ''})("+json.dumps(text)+")")
   if hit:
    try:
     sb.click("//*[self::a or self::button][contains(normalize-space(.),"+json.dumps(text,ensure_ascii=False)+")]",by="xpath",timeout=3)
     log("点击",text,True,"命中按钮",hit,"第",i+1,"次");return True
    except Exception as e:log("真实点击异常",text,hit,e)
   else:log("点击",text,False,"第",i+1,"次")
  sb.sleep(1)
 log("点击失败",texts,"重试",tries,"次仍未点上")
 return False
def days(txt):
 m=re.search(r"到期\s*(\d+)\s*天",txt)
 return int(m.group(1)) if m else None
kwargs=dict(uc=True,headless=False,agent="desktop",locale_code="zh-CN",chromium_arg="--no-sandbox,--disable-dev-shm-usage,--disable-gpu")
if os.getenv("IS_PROXY","false").lower()=="true":
 kwargs["proxy"]=os.getenv("PROXY_SERVER","").strip() or "socks5://127.0.0.1:1080";log("代理",kwargs["proxy"])
with SB(**kwargs) as sb:
 sb.open("https://panel.host-ship.com/auth/login");sb.sleep(3)
 ck=os.getenv("COOKIE","")
 if ck:
  for part in ck.split(";"):
   if "=" in part:
    n,v=part.strip().split("=",1)
    try:sb.add_cookie({"name":n,"value":v,"domain":"panel.host-ship.com","path":"/"})
    except Exception as e:log("cookie",n,e)
  sb.open("https://panel.host-ship.com/");sb.sleep(3);log("cookie登录",sb.get_current_url())
 if "/auth/login" in sb.get_current_url():
  for _ in range(12):
   try:sb.uc_gui_click_captcha()
   except Exception:pass
   sb.sleep(5)
   if sb.execute_script("(()=>{const b=[...document.querySelectorAll('button')].find(x=>(x.innerText||'').trim()==='登录');return !!(b&&!b.disabled)})()"):break
  sb.type('input[name="username"],input[type="text"],input[type="email"]',USERNAME)
  sb.type('input[type="password"]',PASSWORD);click(sb,"登录");sb.sleep(5)
 log("登录后",sb.get_current_url())
 sb.open("https://panel.host-ship.com/");sb.sleep(3)
 log("服务器列表",sb.get_text("body")[:500])
 ids=sb.execute_script("(()=>[...new Set([...document.querySelectorAll('a')].map(a=>a.href).filter(h=>h.includes('/server/')).map(h=>h.split('/server/')[1].split('/')[0]))])()")
 log("获取服务器",ids)
 for sid in ids:
  sb.open(f"https://panel.host-ship.com/server/{sid}");sb.sleep(3)
  before=sb.get_text("body");log(sid,before[:500]);d0=days(before)
  if not click(sb,["续期","Renew"]):log(sid,"续期按钮没点上，失败退出");sys.exit(1)
  sb.sleep(2)
  txt=sb.get_text("body");log(sid,"弹窗尾部",txt[-800:])
  if "Maximum 14 days reached" in txt:log(sid,"已满跳过");continue
  if not click(sb,"增加"):log(sid,"增加按钮没点上，失败退出");sys.exit(1)
  sb.sleep(3)
  sb.sleep(2);sb.open(f"https://panel.host-ship.com/server/{sid}");sb.sleep(3);after=sb.get_text("body");log(sid,"续期后刷新",after[:500]);log(sid,"续期后尾部",after[-500:]);d1=days(after)
  log(sid,"剩余天数",d0,"->",d1)
  if d0 is not None and d1 is not None and d1<=d0:log(sid,"剩余天数没增加，续期未成功，失败退出");sys.exit(1)
  log(sid,"续期成功")
