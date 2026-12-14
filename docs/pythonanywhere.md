# 免费公网部署：PythonAnywhere Beginner

本方案使用 Beginner 免费账户及平台提供的 pythonanywhere.com 地址，不需要自购域名。按当前规则，免费 Web 应用有一个月到期限制，需要查看 Web 页到期提示并延长运行。账户、费用及可用功能以平台实际显示为准；本项目不创建付费资源。

## 1. 注册免费账户

打开 https://www.pythonanywhere.com/registration/register/beginner/ ，注册并完成邮箱验证。记下用户名。PythonAnywhere 账户与博客账户相互独立。

## 2. 在 Bash Console 下载代码

在 Consoles 新建 Bash，执行：

```bash
git clone https://github.com/maiziding/project3-django-blog.git
cd ~/project3-django-blog
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python tools/prepare_pythonanywhere.py
.venv/bin/python manage.py migrate --settings=Blog.production
.venv/bin/python manage.py collectstatic --noinput --settings=Blog.production
.venv/bin/python manage.py createsuperuser --settings=Blog.production
```

WSGI 选择的 Python 版本需要与环境一致。新账户通常支持 Python 3.13；若实际版本列表不同，先核对平台的 Python 版本页。当前锁定依赖要求 Python 3.11 或更高。

配置工具根据服务器登录用户名生成域名。若账户域名不同，显式使用 `--domain 你的实际域名`。重复执行保留原密钥，不改文章或账户。服务器端生成的配置位于被 Git 忽略的 `.local/production.json`，不要上传或发到聊天中。

## 3. 配置 Web 页面

Web → Add a new web app → 使用免费默认域名 → Manual configuration → Python 3.13。

将下列 username 替换为你的 PythonAnywhere 用户名：

- Source code 和 Working directory：`/home/username/project3-django-blog`
- Virtualenv：`/home/username/project3-django-blog/.venv`
- Static files：URL `/static/`，目录 `/home/username/project3-django-blog/staticfiles`
- 打开 Web 页提供的 WSGI configuration file，将内容替换为 `.local/pythonanywhere_wsgi.py` 的内容。可以用 `cat .local/pythonanywhere_wsgi.py` 查看；这个文件只含路径，不含密钥。

保存后点击 Reload。服务由平台 WSGI 运行，不在云端启动 runserver。

## 4. 核对上线

使用 Web 页面显示的 HTTPS 地址，依次核对首页、样式和脚本、注册、登录、发布、编辑、公开阅读及跨用户编辑拒绝。创建线上文章与管理员时使用自己的账户；本机数据库和密码不复制到服务器。

需要演示文章时：

```bash
.venv/bin/python manage.py seed_demo --username 你的博客用户名 --settings=Blog.production
```

实际网页访问和校验通过后，才将域名记为已部署网址。目前准备配置文件本身不代表云端部署完成。

## 常见排查

- 500：先看 Web 页 error log；检查虚拟环境路径、WSGI 内容、生产配置是否已生成。
- 无样式：核对 collectstatic 的完成结果与 `/static/` 映射，随后 Reload。
- 400：核对 `production.json` 中域名与实际域名一致。
- 登录或发布异常：确认使用 HTTPS；保留错误日志并核对 CSRF 处理，不关闭防护。

官方资料：
- https://www.pythonanywhere.com/pricing/
- https://help.pythonanywhere.com/pages/FreeAccountsFeatures/
- https://help.pythonanywhere.com/pages/DeployExistingDjangoProject/
- https://help.pythonanywhere.com/pages/DjangoStaticFiles/
- https://help.pythonanywhere.com/pages/PythonVersions/
