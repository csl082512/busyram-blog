# BusyRam 个人博客

使用 Astro 把 Markdown 文章生成为静态 HTML。手机和桌面共用文章地址。首页展示最新文章，归档按年份排列，标签页按主题索引。项目内的四篇文章和山野版画可作为第一版内容，也可以替换。

## 本地预览

推荐使用与发布工作流一致的 Node.js 22.24.0 和其附带的 npm。在项目根目录运行：

```sh
npm ci
npm run dev
```

打开终端显示的地址（默认 http://127.0.0.1:4321/）。修改 Markdown 后，开发预览会自动刷新。要查看实际发布效果，运行 `npm run build`，然后运行 `npm run preview`。构建产物在 `dist/`。

在 TRAE 中也可以运行「预览已构建的博客」查看 `dist/`。该入口使用 Python 3；修改源码后重新构建即可刷新。

## 写一篇文章

在 `src/content/posts/` 新建 `morning-walk.md`。文件名决定文章地址，例如 `/posts/morning-walk/`。发布后保留文件名，之前分享的链接就能一直使用。

```markdown
---
title: 清晨散步时记下的三件事
description: 在同一个路口停两次，看看光线、声音和路边的树发生了什么变化。
date: 2027-01-02
tags: [生活手记, 写作]
draft: true
---

## 第一次停下来

从这里开始写正文。
```

- 发布时把 `draft` 改为 `false` 或删除该行。草稿不会生成页面。公开仓库里的 Markdown 源文件仍可在 GitHub 查看。
- 用 `##`、`###` 划分章节，系统自动生成目录。桌面目录位于正文右侧，手机可以点开「本文目录」。
- 将图片上传到 `src/assets/`。正文使用相对路径，如 `![图片描述](../../assets/morning.jpg)`。同目录文章的封面可选，在文件头添加下列字段。构建时会为封面生成不同宽度的 WebP 图片。

```yaml
cover:
  src: ../../assets/morning.jpg
  alt: 清晨小路上的树影
```

编辑 `src/pages/about.astro` 可更新「关于」页面。全站配色和排版在 `src/styles/journal.css` 中。

## 首次发布到 GitHub Pages

1. 在 GitHub 准备一个支持 Pages 的仓库。GitHub Free 个人账户可使用公开仓库。将本项目源文件及锁文件推到该仓库的 `main` 分支。
2. 打开仓库 **Settings → Pages → Build and deployment**，将 **Source** 设为 **GitHub Actions**。
3. 在 **Actions → Publish BusyRam to GitHub Pages → Run workflow** 运行首次发布。此后每次推送到 `main` 都会触发构建与发布，包括在 GitHub 网页中编辑并提交 Markdown。
4. 打开部署记录里的站点链接。工作流会使用 Pages 返回的网址构建，因此普通项目仓库的 `/<仓库名>/` 子路径也可以预览。

如果刚建的是空仓库，且本地项目尚未配置远端，可以用以下命令完成第 1 步。将 `OWNER/REPOSITORY` 替换为自己的仓库路径：

```sh
git add .
git commit -m "Set up BusyRam blog"
git remote add origin "https://github.com/OWNER/REPOSITORY.git"
git push -u origin main
```

## 绑定 www.busyram.com

1. 在仓库 **Settings → Pages → Custom domain** 填入 `www.busyram.com` 并保存。
2. 在阿里云选择 **云解析 DNS → busyram.com → 解析设置 → 添加记录**。使用 GitHub 账号 `csl082512` 托管时，记录类型选 **CNAME**，主机记录填 `www`，记录值填 `csl082512.github.io`，TTL 保持默认。[阿里云 DNS 控制台](https://dns.console.aliyun.com/)
3. 等待 Pages 的 DNS 检查通过，证书就绪后勾选 **Enforce HTTPS**。
4. 手动再运行一次发布，让站内路径和文章的标准链接切换到新域名。通过浏览器打开 `https://www.busyram.com/` 检查首页和任意一篇文章。

域名绑定步骤可查阅 [GitHub Pages 自定义域名文档](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)。
