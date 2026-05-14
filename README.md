# ETF 溢价率实时报告 - 腾讯云 SCF 部署指南

> 脚本独立运行，不依赖你的电脑，国内访问速度快，完全免费。

---

## 准备工作

1. 注册腾讯云账号：https://cloud.tencent.com
2. 完成实名认证（个人认证即可，身份证验证）
3. 登录后进入 [云函数 SCF 控制台](https://console.cloud.tencent.com/scf)

---

## 第一步：上传代码到腾讯云

### 1. 创建函数

1. 进入 [SCF 控制台](https://console.cloud.tencent.com/scf) → 点击 **创建部署包上传**
2. 选择 **从头开始**
3. 填写：
   - **函数名称**：`etf-premium-report`
   - **运行环境**：`Python 3.12`
   - **创建方式**：**在线编辑**
4. 点击 **完成**，进入函数编辑页面

### 2. 复制代码

在函数编辑页面：

1. 删除默认的 index.py 内容
2. 把 `app.py` 的全部内容复制粘贴进去
3. 在同一目录下新建文件 `requirements.txt`，内容为：
   ```
   Flask>=2.0
   requests>=2.28
   ```

### 3. 安装依赖

在 **函数配置** → **依赖安装** 中：
- 选择 **pip 安装**
- 依赖包填写：`Flask>=2.0 requests>=2.28`

### 4. 设置触发器

1. 进入 **触发管理** → **创建触发器**
2. **触发方式**：API网关
3. **鉴权方式**：不需要认证（方便手机直接访问）
4. 其他默认 → 点击 **确认**

### 5. 获取访问地址

创建完成后，SCF 会自动分配一个公网 URL，格式类似：
```
https://service-xxxxxxx.gz.apigw.tencentcs.com/release/etf-premium-report
```

**这就是你的永久链接**，手机/电脑/平板都可以打开！

---

## 验证是否成功

访问分配的 URL，看到表格即成功。如果显示 502/500，重新检查：
1. 依赖是否正确安装
2. 函数是否超时（增加超时时间到 60 秒）

---

## 常见问题

**Q: 腾讯云 SCF 免费额度够用吗？**
A: 每月 40 万 GBs，免费额度内随便用。

**Q: 电脑关了服务会停吗？**
A: 不会。代码跑在腾讯云服务器上，24 小时在线。

**Q: 可以绑定自己的域名吗？**
A: 可以，在 SCF 触发器设置中绑定自定义域名。

---

## 本地调试（可选）

如果你想在本地运行：
```bash
pip install -r requirements.txt
python app.py
# 浏览器打开 http://localhost:18765
```

## Docker 部署（可选，用于其他云平台）

```bash
docker build -t etf-report .
docker run -d -p 18765:18765 etf-report
```
