# A/B 双机 FRP 单端口部署说明

本文档记录当前项目的正式公网试用方案，用于部署、排查与回退。

## 1. 当前拓扑

- A 服务器：
  - 运行后端 `FastAPI`
  - 运行前端静态服务
  - 运行本地单端口网关 `18080`
- B 服务器：
  - 作为公网入口
  - 通过 FRP 暴露一个对外端口
- 用户浏览器：
  - 只访问 B 的一个公网端口

当前端口关系如下：

- A 后端：`7860`
- A 前端静态服务：`4173`
- A 本地网关：`18080`
- B 对外端口：`8180`

## 2. 当前 FRP 配置

当前 FRP tenant 配置位于 A 服务器：

- `/data/frp/tenants/sjqi/3ldentalagents.toml`

内容如下：

```toml
[oral_agent_gateway]
type = "tcp"
local_ip = "127.0.0.1"
local_port = 18080
remote_port = 8180
```

自动收敛后，对应渲染文件位于：

- `/var/lib/frp/rendered/sjqi.toml`

## 3. 部署步骤

### 3.1 启动 A 上的应用

```bash
cd /home/sjqi/3LDentalAgents
bash scripts/deploy_oral_agent.sh start
bash scripts/deploy_oral_agent_gateway.sh start
```

### 3.2 确认 A 上本地服务正常

```bash
cd /home/sjqi/3LDentalAgents
bash scripts/deploy_oral_agent.sh status
bash scripts/deploy_oral_agent_gateway.sh status
bash scripts/deploy_oral_agent_gateway.sh health
```

正常情况下应满足：

- `7860` 健康检查返回 `{"status":"ok"}`
- `4173` 返回前端首页
- `18080` 返回前端首页，并且 `/health` 可返回 `{"status":"ok"}`

### 3.3 确认 B 放行公网端口

在云平台控制台中确认 B 已放行：

- `8180/TCP`

### 3.4 对外访问

外部浏览器访问：

- `http://<B的公网IP>:8180/`

## 4. 风险隔离说明

本方案遵循以下原则：

- 不修改 A 或 B 上与本项目无关的线上服务
- 不复用无关项目的 Nginx、站点目录或现有反向代理规则
- 仅新增本项目自己的 FRP tenant 配置
- 对外只开放一个端口，避免直接暴露 A 上多个内部端口

## 5. 排查清单

如果公网访问异常，请按以下顺序排查：

1. 检查 A 上应用是否正常运行：

```bash
cd /home/sjqi/3LDentalAgents
bash scripts/deploy_oral_agent.sh status
bash scripts/deploy_oral_agent_gateway.sh status
```

2. 检查 A 上本地网关是否正常：

```bash
cd /home/sjqi/3LDentalAgents
bash scripts/deploy_oral_agent_gateway.sh health
```

3. 检查 FRP tenant 配置文件是否存在：

```bash
sed -n '1,120p' /data/frp/tenants/sjqi/3ldentalagents.toml
sed -n '1,160p' /var/lib/frp/rendered/sjqi.toml
```

4. 检查 FRP 状态文件是否包含 `sjqi`：

```bash
cat /var/lib/frp/state/desired_tenants.txt
cat /var/lib/frp/state/managed_tenants.txt
cat /var/lib/frp/state/changed_tenants.txt
```

5. 检查 B 的 `8088` 是否已放行

## 6. 回退方式

如果需要撤销本次 FRP 映射，可执行以下操作：

1. 删除 tenant 配置：

```bash
rm /data/frp/tenants/sjqi/3ldentalagents.toml
```

2. 触发 FRP 自动收敛，或等待路径监听自动生效

3. 确认以下文件或状态不再包含 `sjqi`：

```bash
ls /var/lib/frp/rendered
cat /var/lib/frp/state/desired_tenants.txt
cat /var/lib/frp/state/managed_tenants.txt
```

需要注意的是，回退 FRP 映射不会影响 A 上已经运行的前端、后端和本地网关服务，只会取消 B 到 A 的这条公网映射链路。
