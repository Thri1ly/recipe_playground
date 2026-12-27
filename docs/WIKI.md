# 维护 GitHub Wiki

[版本化指南](wiki/Home.md)是编辑入口，`_Sidebar.md` 是侧栏。主仓库和 GitHub Wiki 分属两个 Git 仓库。主仓库合并后，Wiki 内容需要单独同步。

## 准备页面

在主仓库已提交、可公开访问的版本上运行以下 PowerShell 7 代码。它只在临时目录输出 Markdown。顶层 `Home.md` 适合首次建页，所有链接先指向代码仓库。`pages/` 是整组 Wiki 版，页面间使用 Wiki 地址，代码、报告和图片固定到当前提交。

```powershell
$ErrorActionPreference = 'Stop'
$repo = 'https://github.com/Thri1ly/recipe_playground'
$rev = (git rev-parse HEAD).Trim()
if ($rev -notmatch '^[0-9a-f]{40}$') { throw '请在已提交的源码根目录运行' }
$out = Join-Path ([IO.Path]::GetTempPath()) ("recipe-wiki-" + [guid]::NewGuid())
$pages = (New-Item -ItemType Directory -Path (Join-Path $out 'pages') -Force).FullName
$utf8 = [Text.UTF8Encoding]::new($false)
foreach ($file in Get-ChildItem -LiteralPath docs/wiki -Filter '*.md' -File) {
    $md = [IO.File]::ReadAllText($file.FullName)
    $md = $md -replace '\]\(\.\./\.\./([^)]+\.png)\)', ('](https://raw.githubusercontent.com/Thri1ly/recipe_playground/' + $rev + '/$1)')
    $md = $md -replace '\]\(\.\./\.\./([^)]+)\)', ('](' + $repo + '/blob/' + $rev + '/$1)')
    $local = '\]\(([A-Za-z0-9_-]+)\.md\)'
    if ($file.Name -eq 'Home.md') {
        $first = $md -replace $local, ('](' + $repo + '/blob/' + $rev + '/docs/wiki/$1.md)')
        [IO.File]::WriteAllText((Join-Path $out 'Home.md'), $first, $utf8)
    }
    $page = $md -replace $local, ('](' + $repo + '/wiki/$1)')
    [IO.File]::WriteAllText((Join-Path $pages $file.Name), $page, $utf8)
}
$out
```

如果已启用 Wiki，但 `git ls-remote https://github.com/Thri1ly/recipe_playground.wiki.git` 返回仓库不存在，请先由有权限的维护者登录 GitHub，在项目 Wiki 标签页创建首个 **Home** 页面，使用上面生成的顶层 Home.md 正文。已有 Wiki 可跳过这一步。

## 在隔离副本同步

在同一窗口克隆，核对远端和现有页面。若有同名页面的独立改动，请先合并内容。不要删除其他页面。

```powershell
$wiki = Join-Path $out 'wiki'
git clone https://github.com/Thri1ly/recipe_playground.wiki.git $wiki
if ($LASTEXITCODE -ne 0) { throw '请检查 Wiki 初始化与访问权限' }
git -C $wiki ls-files
Get-ChildItem -LiteralPath $pages -Name
```

核对后只复制这组 Markdown。检查差异、侧栏、链接中的提交号与截图路径。若本次无变化则无需创建提交。

```powershell
foreach ($page in Get-ChildItem -LiteralPath $pages -Filter '*.md' -File) {
    Copy-Item -LiteralPath $page.FullName -Destination (Join-Path $wiki $page.Name)
    git -C $wiki add -- $page.Name
}
git -C $wiki diff --cached --stat
git -C $wiki diff --cached --check
git -C $wiki diff --cached
```

使用维护者自己的 GitHub noreply 身份在该副本提交，普通 `git -C $wiki push origin HEAD` 推送到克隆的默认分支。若远端有更新，重新克隆并复核差异。核对 `git -C $wiki rev-parse HEAD` 与 `git -C $wiki ls-remote origin HEAD`，再在 GitHub 实际打开首页、侧栏、案例图片和证据链接。
