## 🚀 HostShip 自动续期（GitHub Actions）

定时登录自动续期 [HostShip](https://panel.host-ship.com) 服务器，每 3 天北京时间 10:17 运行，一次续期增加 3 天、最多 14 天，满 14 天跳过。

### 🔐 Secrets

| Secret | 必填 | 说明 |
|---|---|---|
| COOKIE | ✅ | 登录 ck |
| USERNAME | ❌ | 用户名 |
| PASSWORD | ❌ | 密码 |
| NODE_LINK | ❌ | 代理链接，没有走本地 |
| TG_BOT_TOKEN | ❌ | Telegram Bot Token |
| TG_CHAT_ID | ❌ | Telegram Chat ID |

### 获取 ck
1. 电脑浏览器登录 panel.host-ship.com
2. 按 F12，Application → Cookies → panel.host-ship.com
3. 复制 cf_clearance、remember_web_...、XSRF-TOKEN、jexactyl_session，拼成 `名字=值; 名字=值`
4. 填到 Secrets 的 COOKIE

## 部署
1. fork 本项目，Actions 允许工作流
2. Settings → Secrets and variables → Actions 添加 COOKIE
3. Actions 手动运行测试

## 注意
- ck 过期要重新获取
- cron 时间不一定准确

## ⚠️ 免责声明
- 本程序仅供学习了解，非盈利目的，如转载须注明来源。
- 使用本程序必须遵守部署服务器所在地、所在国家和用户所在国家的法律法规，程序作者不对使用者任何不当行为负责。
