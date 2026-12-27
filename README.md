# Chunkfare

首页没改，为什么首次加载多了几十 KB？Chunkfare 读取 Vite 构建清单，把每个入口要加载的文件列出来。把体积上限写进 CI，就能在合并前发现这笔开销。

试试仓库里的三页小站清单。Python 3.9 或更高版本就够了。

```sh
python3 chunkfare.py examples/site
python3 chunkfare.py examples/site --budget 1000 --html bill.html
```

第二条会返回 1，仍会写出报告。打开 `bill.html`，点一下 `index.html`。地图脚本和图钉都在按需列表里。换到 `atlas.html`，它们就算进初始开销了。地图样式同时挂在两个节点上，只收一次。

![切换入口，查看初始体积和共享文件](docs/preview.png)

## 接入自己的构建

打开 Vite 的 `build.manifest`，构建完成后执行以下命令。这里给每个入口留了 150 KiB。

```sh
python3 chunkfare.py dist --budget 153600 --json > costs.json
```

默认读取 `dist/.vite/manifest.json`。清单另存时传 `--manifest dist/manifest.json`，资源始终相对第一个参数解析。HTML 输出只新建文件，同名会报错。脚本和 `report.html` 放在一起即可搬走。

- 返回 0 表示未设预算或全部达标，恰好等于上限也算达标。
- 返回 1 表示至少一个入口的初始 gzip 字节数超额。JSON 中查 `entries[].over`，再从 `resources[路径].initial` 和 `.lazy` 找引用它的入口。
- 返回 2 表示输入、参数或读写出错。错误写到标准错误，不能把这次检查当作通过。

## 这笔账怎么算

从每个 `isEntry` 出发沿 `imports` 取全集，合并各节点的 `file`、`css` 和 `assets`。再沿静态和动态引用一起走一遍，减去初始文件，得到所有按需分支的并集。按清单里的相对路径去重，逐文件 gzip 9 级压缩后求和。各入口按冷启动单算，跨页缓存不抵扣。

这是一份静态估算。清单列出的图片即使没进入视口也可能被算入，清单外的 HTML、外链、请求头和运行时拼出的 URL 都不计入。按需合计不代表一次点击的成本。仓库里附有一份手写的小站清单和对应文件，可逐个核对。

在仓库根目录运行 `python3 -m unittest discover` 可复查循环依赖、共享归属、预算边界和越界路径等情况。

MIT · #deClaude
