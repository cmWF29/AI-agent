---
source: ai_new/modules/agent/web/data/console/app.js
hash: ed4ab7c72d517664475d5744763255e460127b1ca7313c941a78106dd9c20330
symbols:
- readJson
- jsonBody
- uiText
- roleLabel
- applyShell
- readCookie
- clearToken
- headers
- esc
- renderMarkdown
- run
- runBatch
- banner
- copyText
- gateMessage
- when
- viewSpec
- viewParams
- defaultView
- qsOf
- parseURL
- stashPage
- go
- boot
- adoptViews
- menusFromViews
- typing
- schedulePoll
- closeStream
- applyDraft
- openStream
- resolvePage
- runDemandId
- mountSecretaryStatus
- rpcDirect
- mountCloudChannel
- mountAuthBanner
- scrollKeyOf
- scrollMarks
- scrollRestore
- applyFilter
- missingPageHtml
- render
- deckKeyOf
- captureDecks
- restoreDecks
- keepKey
- keepPage
- restorePage
- openInvalidate
- hitInvalidate
- refreshAs
- pruneActs
- doneRefresh
- crumbUp
- renderCrumb
- wireText
- $
- token
- inline
- closeList
- flushPara
- cellsOf
- isTableHead
- inner
- fallback
- roles
- qc
- name
- nexts
- profile
- lastRun
- firstProvider
- kv
- find
- apply
- verify
- label
- parent
- missing
- draft
- th
- items
- spec
- sec
- parts
- cut
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# app.js

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-web.md 尚未写，按 docs/design/README.md 模板补）

## 概览

前端 JS 模块：按函数/常量登记摘要。

## 符号

### `readJson`（js-function）— 源码第 7 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:7`

### `jsonBody`（js-function）— 源码第 8 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:8`

### `uiText`（js-function）— 源码第 22 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:22`

### `roleLabel`（js-function）— 源码第 27 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:27`

### `applyShell`（js-function）— 源码第 29 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:29`

### `readCookie`（js-function）— 源码第 64 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:64`

### `clearToken`（js-function）— 源码第 69 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:69`

### `headers`（js-function）— 源码第 74 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:74`

### `esc`（js-function）— 源码第 79 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:79`

### `renderMarkdown`（js-function）— 源码第 86 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:86`

### `run`（js-function）— 源码第 164 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:164`

### `runBatch`（js-function）— 源码第 197 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:197`

### `banner`（js-function）— 源码第 228 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:228`

### `copyText`（js-function）— 源码第 240 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:240`

### `gateMessage`（js-function）— 源码第 266 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:266`

### `when`（js-function）— 源码第 270 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:270`

### `viewSpec`（js-function）— 源码第 285 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:285`

### `viewParams`（js-function）— 源码第 286 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:286`

### `defaultView`（js-function）— 源码第 287 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:287`

### `qsOf`（js-function）— 源码第 293 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:293`

### `parseURL`（js-function）— 源码第 302 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:302`

### `stashPage`（js-function）— 源码第 325 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:325`

### `go`（js-function）— 源码第 335 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:335`

### `boot`（js-function）— 源码第 347 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:347`

### `adoptViews`（js-function）— 源码第 383 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:383`

### `menusFromViews`（js-function）— 源码第 400 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:400`

### `typing`（js-function）— 源码第 423 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:423`

### `schedulePoll`（js-function）— 源码第 428 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:428`

### `closeStream`（js-function）— 源码第 443 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:443`

### `applyDraft`（js-function）— 源码第 448 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:448`

### `openStream`（js-function）— 源码第 467 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:467`

### `resolvePage`（js-function）— 源码第 484 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:484`

### `runDemandId`（js-function）— 源码第 505 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:505`

### `mountSecretaryStatus`（js-function）— 源码第 517 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:517`

### `rpcDirect`（js-function）— 源码第 559 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:559`

### `mountCloudChannel`（js-function）— 源码第 569 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:569`

### `mountAuthBanner`（js-function）— 源码第 607 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:607`

### `scrollKeyOf`（js-function）— 源码第 620 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:620`

### `scrollMarks`（js-function）— 源码第 621 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:621`

### `scrollRestore`（js-function）— 源码第 635 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:635`

### `applyFilter`（js-function）— 源码第 689 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:689`

### `missingPageHtml`（js-function）— 源码第 727 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:727`

### `render`（js-function）— 源码第 741 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:741`

### `deckKeyOf`（js-function）— 源码第 803 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:803`

### `captureDecks`（js-function）— 源码第 811 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:811`

### `restoreDecks`（js-function）— 源码第 818 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:818`

### `keepKey`（js-function）— 源码第 831 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:831`

### `keepPage`（js-function）— 源码第 832 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:832`

### `restorePage`（js-function）— 源码第 845 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:845`

### `openInvalidate`（js-function）— 源码第 873 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:873`

### `hitInvalidate`（js-function）— 源码第 890 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:890`

### `refreshAs`（js-function）— 源码第 905 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:905`

### `pruneActs`（js-function）— 源码第 963 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:963`

### `doneRefresh`（js-function）— 源码第 972 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:972`

### `crumbUp`（js-function）— 源码第 981 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:981`

### `renderCrumb`（js-function）— 源码第 986 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:986`

### `wireText`（js-function）— 源码第 1004 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:1004`

### `$`（js-function）— 源码第 9 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:9`

### `token`（js-function）— 源码第 68 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:68`

### `inline`（js-function）— 源码第 94 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:94`

### `closeList`（js-function）— 源码第 104 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:104`

### `flushPara`（js-function）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:105`

### `cellsOf`（js-function）— 源码第 107 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:107`

### `isTableHead`（js-function）— 源码第 113 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:113`

### `inner`（js-function）— 源码第 183 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:183`

### `fallback`（js-function）— 源码第 242 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:242`

### `roles`（js-function）— 源码第 451 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:451`

### `qc`（js-function）— 源码第 521 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:521`

### `name`（js-function）— 源码第 548 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:548`

### `nexts`（js-function）— 源码第 550 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:550`

### `profile`（js-function）— 源码第 585 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:585`

### `lastRun`（js-function）— 源码第 586 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:586`

### `firstProvider`（js-function）— 源码第 587 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:587`

### `kv`（js-function）— 源码第 593 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:593`

### `find`（js-function）— 源码第 637 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:637`

### `apply`（js-function）— 源码第 648 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:648`

### `verify`（js-function）— 源码第 672 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:672`

### `label`（js-function）— 源码第 700 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:700`

### `parent`（js-function）— 源码第 729 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:729`

### `missing`（js-function）— 源码第 747 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:747`

### `draft`（js-function）— 源码第 775 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:775`

### `th`（js-function）— 源码第 788 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:788`

### `items`（js-function）— 源码第 883 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:883`

### `spec`（js-function）— 源码第 917 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:917`

### `sec`（js-function）— 源码第 939 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:939`

### `parts`（js-function）— 源码第 990 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:990`

### `cut`（js-function）— 源码第 1005 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/app.js:1005`
