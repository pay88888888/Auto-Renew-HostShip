import os,sys
from seleniumbase import SB
USERNAME=os.getenv("USERNAME","");PASSWORD=os.getenv("PASSWORD","")
SERVERS=[s.strip() for s in os.getenv("SERVER_IDS","7c43a7b2,8b1903b8").split(",") if s.strip()]
def log(*a):print("[*]",*a,flush=True)
def click(sb,text):
 for _ in range(10):
  ok=sb.execute_script("(function(t){const e=[...document.querySelectorAll('a,button')].find(x=>(x.innerText||'').trim().includes(t)&&x.getBoundingClientRect().width>0&&!x.disabled);if(e){e.click();return true}return false})("+__import__('json').dumps(text)+")")
  log("点击",text,ok)
  if ok:return True
  sb.sleep(1)
 return False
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
 try:sb.uc_gui_click_captcha()
 except Exception as e:log(e)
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
 for sid in (ids or SERVERS):
  sb.open(f"https://panel.host-ship.com/server/{sid}");sb.sleep(3)
  log(sid,sb.get_text("body")[:500])
  click(sb,"Renew");sb.sleep(2);click(sb,"续期");sb.sleep(3)
  log(sid,"续期后",sb.get_text("body")[:500])
