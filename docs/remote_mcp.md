# 远程 MCP 连接说明

当前实现采用 **stdio 启动命令** 作为 MCP 入口（见 `.env` 的 `MCP_*_CMD`），因此远程 MCP 的接入方式是：

> **远程服务 → 本地代理（stdio） → 本项目**

## 一、为什么需要本地代理？

本项目的 MCP 调用是通过“启动一个本地进程并用 stdio 通信”完成的。  
远端 MCP 服务（HTTP/SSE/WebSocket）需要通过**本地代理**将远程协议转换成 stdio MCP。

## 二、接入流程

1. **确认远程 MCP 的连接方式**  
   - 远程服务是否提供 HTTP/SSE/WS？是否有官方客户端或代理工具？

2. **准备本地代理**  
   - 代理职责：启动后，对本地 stdio 提供 MCP 接口，并把请求转发到远程 MCP。  
   - 代理可以是官方示例或自行编写的轻量桥接脚本。

3. **在 `.env` 中配置启动命令**  
   ```bash
   MCP_WEBSEARCH_CMD="python /path/to/your/remote_proxy.py"
   MCP_NEWS_TRENDS_CMD="python /path/to/your/remote_proxy.py"
   MCP_FILESYSTEM_CMD="python /path/to/your/remote_proxy.py"
   ```

4. **验证**  
   - 用 `python -m src.main` 运行，观察工具是否能返回结果

## 三、常见接入策略

### 策略 A：使用官方代理（服务方已提供时）
优点：稳定、维护成本低  
缺点：依赖服务商

### 策略 B：自建轻量代理
优点：可控、可定制  
缺点：需要开发与维护

## 四、代理脚本与接入方式（最终版）

已提供模板：`nrcz/src/mcp/servers/remote_proxy_template.py`  
请配置 `.env` 中的 `REMOTE_MCP_*` 变量，并把 `MCP_*_CMD` 指向该脚本：

```bash
MCP_WEBSEARCH_CMD="python src/mcp/servers/remote_proxy_template.py"
MCP_NEWS_TRENDS_CMD="python src/mcp/servers/remote_proxy_template.py"
MCP_FILESYSTEM_CMD="python src/mcp/servers/remote_proxy_template.py"
```

非 HTTP JSON 的远程协议需自行替换该模板实现。
