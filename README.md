# Glama Register Enhanced

增强版 Glama.ai 自动注册工具，集成了 Turnstile 人机验证绕过技术。

## 功能特点

- 自动注册 Glama.ai 账户
- 集成 Turnstile 人机验证绕过
- 自动获取并输入 OTP 验证码
- 保存登录 cookies
- Docker 容器化部署支持

## 快速开始

### 本地运行

1. 安装依赖：
```bash
pip install -r requirements.txt
```

2. 运行脚本：
```bash
python glama_register_enhanced.py
```

### Docker 部署

#### 方式一：使用 Docker Compose（推荐）

1. 构建并启动容器：
```bash
docker-compose up -d
```

2. 查看日志：
```bash
docker-compose logs -f
```

3. 停止容器：
```bash
docker-compose down
```

#### 方式二：使用 Docker 命令

1. 构建镜像：
```bash
docker build -t glama-register:latest .
```

2. 运行容器：
```bash
docker run -d \
  --name glama-register \
  -e ENABLE_HEADLESS=true \
  -v $(pwd)/cookies:/app/cookies \
  -v $(pwd)/logs:/app/logs \
  glama-register:latest
```

3. 查看容器日志：
```bash
docker logs -f glama-register
```

### GitHub Actions 部署

本项目提供了两个 GitHub Actions 工作流，支持手动触发运行：

#### 1. 原生运行方式 (run-glama-register.yml)

在 GitHub 仓库的 Actions 标签页中选择 "Run Glama Register"，点击 "Run workflow" 并填写参数：

- **name**: 用户名（可选，留空自动生成）
- **email**: 邮箱地址（可选，留空自动生成）
- **headless**: 是否使用无头模式（默认：true）

#### 2. Docker 运行方式 (run-glama-register-docker.yml)【推荐】

在 GitHub 仓库的 Actions 标签页中选择 "Run Glama Register (Docker)"，点击 "Run workflow" 并填写参数：

- **name**: 用户名（可选，留空自动生成）
- **email**: 邮箱地址（可选，留空自动生成）
- **count**: 注册账号数量（默认：1）

**特点**：
- 使用 Docker 容器运行，环境更稳定
- 支持批量注册多个账号
- 自动保存 cookies 和日志为 artifacts
- artifacts 保留 30 天（cookies）和 7 天（日志）
- 自动清理超过 7 天的旧 artifacts

**查看结果**：
1. 在 Actions 运行完成后，点击对应的运行记录
2. 在页面底部的 "Artifacts" 部分下载保存的 cookies 和日志

## 环境变量

- `ENABLE_HEADLESS`: 是否启用无头模式（默认：false，Docker 中默认为 true）
- `PYTHONUNBUFFERED`: Python 输出缓冲设置（默认：1）

## 目录结构

```
.
├── glama_register_enhanced.py  # 主程序
├── requirements.txt            # Python 依赖
├── Dockerfile                  # Docker 镜像定义
├── docker-compose.yml          # Docker Compose 配置
├── .dockerignore              # Docker 构建忽略文件
├── turnstilePatch/            # Turnstile 绕过扩展
│   ├── manifest.json
│   └── script.js
├── cookies/                   # 保存的 cookies（自动创建）
└── logs/                      # 日志文件（可选）
```

## 注意事项

1. **Chrome 浏览器**：需要安装 Chrome/Chromium 浏览器
2. **Linux 环境**：可能需要额外安装 chromium-driver
3. **Docker 环境**：已包含所有必要依赖，无需额外配置
4. **邮箱服务**：使用临时邮箱服务，确保网络连接正常

## 故障排除

### 常见问题

1. **Chrome 启动失败**
   - 确保 Chrome 已正确安装
   - Docker 环境下检查是否有足够的内存

2. **Turnstile 验证失败**
   - 确保 turnstilePatch 扩展已正确加载
   - 检查网络连接是否正常

3. **OTP 获取失败**
   - 检查临时邮箱服务是否可用
   - 确保网络请求没有被防火墙阻止

### 调试模式

设置 `enable_register_log = True` 可以查看详细的调试信息。

## 开发

### 运行测试
```bash
python -m pytest tests/
```

### 代码格式化
```bash
black glama_register_enhanced.py
```

### 代码检查
```bash
flake8 glama_register_enhanced.py
```

## 许可证

本项目仅供学习和研究使用，请勿用于商业用途。

## 贡献

欢迎提交 Issue 和 Pull Request。