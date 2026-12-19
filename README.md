# 获客助手（第一版）

说说你的生意，AI 帮你在抖音评论区找到正在问价的客户，自动私信，问到价格时转给老板回答。

**第一版包含：** 手机号登录 · 对话生成客户画像 · 授权用户自己的抖音号 · 抖音评论区采集 · 规则粗筛 + 大模型精核 · 潜客卡 · 自动私信（限速、失败自动暂停）· 读取回复并提取手机号/微信 · 问价转人工 + 报价库 · 线索库与导出 · 数据看板与任务健康提醒。

快手、小红书、工商数据、地图渠道在第二阶段。

---

## 一、部署到服务器（阿里云 Ubuntu 22.04 为例）

服务器建议 **2 核 4G 以上**（每个浏览器约占 500MB 内存）。

### 最快：一键部署脚本

用 root 登录服务器后执行：

```bash
apt-get update -y && apt-get install -y git
cd /root && git clone https://github.com/yongqian0224-sudo/Aiget.git
cd Aiget && bash deploy.sh
```

脚本会自动：安装 Docker → 配置国内镜像加速 → 生成 `.env` 并随机生成密码 → 提示你粘贴大模型 API Key（屏幕不显示）→ 构建并启动。可以重复执行。

以后更新代码：`cd /root/Aiget && git pull && bash deploy.sh`

下面是手动部署的分步说明，脚本出问题时再看。

### 1. 安装 Docker

```bash
curl -fsSL https://get.docker.com | bash -s docker --mirror Aliyun
sudo systemctl enable --now docker
```

国内服务器拉镜像慢或失败时，配置镜像加速（阿里云控制台 → 容器镜像服务 → 镜像加速器，复制你的专属地址）：

```bash
sudo mkdir -p /etc/docker
echo '{"registry-mirrors": ["https://你的加速器地址.mirror.aliyuncs.com"]}' | sudo tee /etc/docker/daemon.json
sudo systemctl restart docker
```

### 2. 下载代码并配置

```bash
git clone https://github.com/yongqian0224-sudo/aiget.git
cd aiget
cp .env.example .env
nano .env      # 改 DB_PASSWORD、JWT_SECRET、LLM_API_KEY，其余先保持默认
```

### 3. 启动

```bash
docker compose up -d --build
```

第一次构建大约 5–15 分钟。完成后浏览器打开 `http://你的服务器IP` 就能看到登录页。

> 阿里云安全组要放行 **80 端口**（控制台 → 云服务器 ECS → 安全组 → 入方向 → 添加 80）。

### 4. 第一次登录

`.env` 里 `SMS_MODE=console` 时不会真发短信，验证码打印在日志里：

```bash
docker compose logs backend | grep 验证码
```

正式上线前，把 `SMS_MODE` 改成 `aliyun` 并填好阿里云短信的 4 项配置（`backend/app/auth.py` 里 `_send_aliyun` 需要补上调用，见注释）。

---

## 二、日常运维

| 要做的事 | 命令 |
| --- | --- |
| 看后端日志 | `docker compose logs -f backend` |
| 看抖音任务日志 | `docker compose logs -f worker` |
| 更新代码后重新部署 | `git pull && docker compose up -d --build` |
| 重启 | `docker compose restart` |
| 停止 | `docker compose down`（数据不会丢） |
| 看抖音出错截图 | `docker compose exec worker ls /data/debug`，复制出来：`docker compose cp worker:/data/debug ./debug` |

---

## 三、抖音部分第一次上线前要校准

抖音网页会改版，以下文件里的 **SEL / 接口地址** 是按当前网页版写的，第一次部署后需要实测一遍：

1. **授权登录** `backend/worker/douyin/login.py`：在页面上授权一个测试抖音号。卡住时看 `/data/debug` 截图，对照修改 `SEL`。
2. **采集** `backend/worker/douyin/collect.py`：靠监听抖音页面自己请求的接口（`/aweme/v1/web/search/item/`、`/aweme/v1/web/comment/list/`）拿数据。看 worker 日志里"读了 N 个视频，新增 N 条线索"，为 0 时看截图。
3. **私信** `backend/worker/douyin/dm.py`：最依赖页面结构。先在「设置」里把每日上限改成 1–2 条，用自己的小号测试，确认能发出、能读到回复后再放开。

调试时可以把 `.env` 里 `HEADLESS=false` 配合远程桌面看浏览器操作（服务器需要装桌面环境，一般不必要，看截图就够）。

把日志或截图发给 AI，让它改对应的 SEL 即可。

---

## 四、重要风险

- 自动私信使用用户自己的抖音号，**可能被抖音限流甚至封号**。系统已做：单号每日上限（默认 30）、随机间隔 3–12 分钟、逐字输入、连续失败 10 次自动暂停。开通时需让用户知情同意。
- 抖音登录状态会过期（首次授权几天内常见一次），系统会在对话里提醒用户重新授权。
- 只采集公开评论，不绕过验证码；遇到滑块验证会停下并提示用户稍后再试。
- 上线前建议请律师看一下用户协议和隐私政策（个人信息保护法）。

---

## 五、代码结构

```
backend/
  app/                 后端 API（FastAPI）
    main.py            入口
    models.py          数据库表
    auth.py            手机号验证码登录
    llm.py             大模型调用（兼容 OpenAI 接口）
    routers/           接口：登录、对话、抖音授权、线索/看板/设置/报价库
    services/          画像生成、两级筛选、私信话术、统计
  worker/              后台任务（Celery + Playwright）
    tasks.py           采集、筛选、自动私信、读回复、健康监控、定时调度
    douyin/            抖音：浏览器、登录、采集、私信
frontend/              网页（React）：登录、对话、线索库、看板、设置
docker-compose.yml     一键启动：数据库、Redis、后端、worker、网页
```
