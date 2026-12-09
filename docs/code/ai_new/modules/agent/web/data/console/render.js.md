---
source: ai_new/modules/agent/web/data/console/render.js
hash: 15afc3133aa1b83e2da550226d294a6ff6518c659070f71de30e176c880a8d82
symbols:
- foldLoad
- foldSet
- foldAttr
- foldBox
- regAct
- ctlSlug
- ctlOf
- actIndex
- buttonHtml
- badgeTone
- badgeHtml
- statusKind
- statusText
- emptyHtml
- cardsHtml
- shareChips
- tableHtml
- paletteOf
- speakerOf
- bubbleClass
- avatarColor
- initial
- memberIndexOf
- msgAvatarHtml
- draftBubbleHtml
- outboxHtml
- roleOf
- taskOf
- eventText
- atSeconds
- clockText
- timeText
- dayKeyOf
- dayLabelOf
- groupEvents
- eventGroupHtml
- toolCallPayload
- callKey
- pairItems
- toolBrief
- toolResultBody
- toolCardHtml
- toolCallCard
- toolBodyHtml
- parseReplyObject
- decodeJsonish
- replyTextOf
- legacyQuestionsOf
- questionsOf
- hashText
- qidOf
- normQuestions
- questionCardHtml
- itemHtml
- stampCtl
- toolGroupHtml
- groupBody
- bubbleGroupBreak
- renderBubbles
- streamHtml
- roleStageOf
- awaitingUser
- roleBoardHtml
- todoBoardHtml
- wireHtml
- rawHtml
- ticketNoChipHtml
- ticketCopyFlash
- copyTicketNo
- viewMembers
- syncAttrs
- patchTree
- mountViewHtml
- chatHtml
- toolMetaChips
- toolCollectTexts
- toolTraceHtml
- treeDocHtml
- treeNodeHtml
- fillLazyTree
- secHead
- statsHtml
- wfMs
- wfStart
- wfDur
- wfFmt
- waterfallHtml
- mapHtml
- flowHtml
- dagEdgeTo
- dagBackSet
- dagGraphSpec
- dagTransitionsHtml
- dagCard
- dagHtml
- gateHtml
- filterBarHtml
- treeHtml
- kvHtml
- docHtml
- composerHtml
- clickMachineHtml
- clickKindsHtml
- userPagesHtml
- userRoutesHtml
- userElemsHtml
- stackRowKey
- stackHtml
- sectionHtml
- pruneEmptyCards
- expandFolds
- headHtml
- mountGraphs
- groupSections
- composeBody
- renderView
- acts
- badge
- metaVal
- meta
- pav
- value
- me
- hit
- only
- startOfDay
- md
- fn
- res
- qs
- toHtml
- lastAt
- daySep
- flush
- mc
- resolveId
- childOf
- nextTxt
- head
- w
- size
- fail
- proj
- metaBits
- headMain
- draft
- summary
- push
- seg
- click
- here
- v
- inferParent
- parentOf
- depthOf
- nodeOf
- cols
- want
- node
- dfs
- when
- g
- rows
- chip
- view
- m
- inChips
- outChips
- inv
- gateOf
- fields
- marks
- deckRows
- deckId
- deckAside
- badges
generated: gen_docs.py v1
updated_at: '2026-11-23T04:10:21'
---

# render.js

> 由 `scripts/gen_docs.py` 生成；手改会被下次生成覆盖。
> 读法：先读设计文档（设计意图/不变量/失败语义/改动路径），再按本文件符号表定位到源码行；
> 不要整文件通读源码——本表每行都给了行号。
> 设计文档：（docs/design/agent-web.md 尚未写，按 docs/design/README.md 模板补）

## 概览

前端 JS 模块：按函数/常量登记摘要。

## 符号

### `foldLoad`（js-function）— 源码第 8 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:8`

### `foldSet`（js-function）— 源码第 19 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:19`

### `foldAttr`（js-function）— 源码第 28 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:28`

### `foldBox`（js-function）— 源码第 35 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:35`

### `regAct`（js-function）— 源码第 46 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:46`

### `ctlSlug`（js-function）— 源码第 54 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:54`

### `ctlOf`（js-function）— 源码第 59 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:59`

### `actIndex`（js-function）— 源码第 63 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:63`

### `buttonHtml`（js-function）— 源码第 66 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:66`

### `badgeTone`（js-function）— 源码第 84 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:84`

### `badgeHtml`（js-function）— 源码第 91 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:91`

### `statusKind`（js-function）— 源码第 99 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:99`

### `statusText`（js-function）— 源码第 105 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:105`

### `emptyHtml`（js-function）— 源码第 108 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:108`

### `cardsHtml`（js-function）— 源码第 122 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:122`

### `shareChips`（js-function）— 源码第 196 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:196`

### `tableHtml`（js-function）— 源码第 209 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:209`

### `paletteOf`（js-function）— 源码第 274 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:274`

### `speakerOf`（js-function）— 源码第 275 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:275`

### `bubbleClass`（js-function）— 源码第 294 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:294`

### `avatarColor`（js-function）— 源码第 311 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:311`

### `initial`（js-function）— 源码第 319 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:319`

### `memberIndexOf`（js-function）— 源码第 323 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:323`

### `msgAvatarHtml`（js-function）— 源码第 329 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:329`

### `draftBubbleHtml`（js-function）— 源码第 335 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:335`

### `outboxHtml`（js-function）— 源码第 345 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:345`

### `roleOf`（js-function）— 源码第 365 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:365`

### `taskOf`（js-function）— 源码第 370 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:370`

### `eventText`（js-function）— 源码第 375 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:375`

### `atSeconds`（js-function）— 源码第 392 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:392`

### `clockText`（js-function）— 源码第 400 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:400`

### `timeText`（js-function）— 源码第 410 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:410`

### `dayKeyOf`（js-function）— 源码第 416 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:416`

### `dayLabelOf`（js-function）— 源码第 422 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:422`

### `groupEvents`（js-function）— 源码第 436 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:436`

### `eventGroupHtml`（js-function）— 源码第 450 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:450`

### `toolCallPayload`（js-function）— 源码第 472 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:472`

### `callKey`（js-function）— 源码第 480 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:480`

### `pairItems`（js-function）— 源码第 481 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:481`

### `toolBrief`（js-function）— 源码第 533 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:533`

### `toolResultBody`（js-function）— 源码第 562 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:562`

### `toolCardHtml`（js-function）— 源码第 582 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:582`

### `toolCallCard`（js-function）— 源码第 600 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:600`

### `toolBodyHtml`（js-function）— 源码第 605 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:605`

### `parseReplyObject`（js-function）— 源码第 616 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:616`

### `decodeJsonish`（js-function）— 源码第 630 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:630`

### `replyTextOf`（js-function）— 源码第 650 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:650`

### `legacyQuestionsOf`（js-function）— 源码第 659 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:659`

### `questionsOf`（js-function）— 源码第 680 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:680`

### `hashText`（js-function）— 源码第 689 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:689`

### `qidOf`（js-function）— 源码第 694 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:694`

### `normQuestions`（js-function）— 源码第 699 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:699`

### `questionCardHtml`（js-function）— 源码第 717 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:717`

### `itemHtml`（js-function）— 源码第 736 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:736`

### `stampCtl`（js-function）— 源码第 750 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:750`

### `toolGroupHtml`（js-function）— 源码第 757 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:757`

### `groupBody`（js-function）— 源码第 765 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:765`

### `bubbleGroupBreak`（js-function）— 源码第 778 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:778`

### `renderBubbles`（js-function）— 源码第 783 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:783`

### `streamHtml`（js-function）— 源码第 839 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:839`

### `roleStageOf`（js-function）— 源码第 868 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:868`

### `awaitingUser`（js-function）— 源码第 905 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:905`

### `roleBoardHtml`（js-function）— 源码第 913 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:913`

### `todoBoardHtml`（js-function）— 源码第 949 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:949`

### `wireHtml`（js-function）— 源码第 969 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:969`

### `rawHtml`（js-function）— 源码第 986 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:986`

### `ticketNoChipHtml`（js-function）— 源码第 1002 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1002`

### `ticketCopyFlash`（js-function）— 源码第 1016 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1016`

### `copyTicketNo`（js-function）— 源码第 1026 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1026`

### `viewMembers`（js-function）— 源码第 1039 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1039`

### `syncAttrs`（js-function）— 源码第 1047 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1047`

### `patchTree`（js-function）— 源码第 1053 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1053`

### `mountViewHtml`（js-function）— 源码第 1073 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1073`

### `chatHtml`（js-function）— 源码第 1093 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1093`

### `toolMetaChips`（js-function）— 源码第 1150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1150`

### `toolCollectTexts`（js-function）— 源码第 1161 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1161`

### `toolTraceHtml`（js-function）— 源码第 1170 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1170`

### `treeDocHtml`（js-function）— 源码第 1188 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1188`

### `treeNodeHtml`（js-function）— 源码第 1205 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1205`

### `fillLazyTree`（js-function）— 源码第 1240 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1240`

### `secHead`（js-function）— 源码第 1268 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1268`

### `statsHtml`（js-function）— 源码第 1274 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1274`

### `wfMs`（js-function）— 源码第 1287 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1287`

### `wfStart`（js-function）— 源码第 1288 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1288`

### `wfDur`（js-function）— 源码第 1289 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1289`

### `wfFmt`（js-function）— 源码第 1290 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1290`

### `waterfallHtml`（js-function）— 源码第 1295 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1295`

### `mapHtml`（js-function）— 源码第 1351 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1351`

### `flowHtml`（js-function）— 源码第 1380 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1380`

### `dagEdgeTo`（js-function）— 源码第 1421 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1421`

### `dagBackSet`（js-function）— 源码第 1425 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1425`

### `dagGraphSpec`（js-function）— 源码第 1448 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1448`

### `dagTransitionsHtml`（js-function）— 源码第 1478 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1478`

### `dagCard`（js-function）— 源码第 1487 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1487`

### `dagHtml`（js-function）— 源码第 1506 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1506`

### `gateHtml`（js-function）— 源码第 1519 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1519`

### `filterBarHtml`（js-function）— 源码第 1534 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1534`

### `treeHtml`（js-function）— 源码第 1539 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1539`

### `kvHtml`（js-function）— 源码第 1545 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1545`

### `docHtml`（js-function）— 源码第 1561 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1561`

### `composerHtml`（js-function）— 源码第 1573 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1573`

### `clickMachineHtml`（js-function）— 源码第 1604 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1604`

### `clickKindsHtml`（js-function）— 源码第 1634 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1634`

### `userPagesHtml`（js-function）— 源码第 1653 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1653`

### `userRoutesHtml`（js-function）— 源码第 1675 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1675`

### `userElemsHtml`（js-function）— 源码第 1693 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1693`

### `stackRowKey`（js-function）— 源码第 1736 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1736`

### `stackHtml`（js-function）— 源码第 1737 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1737`

### `sectionHtml`（js-function）— 源码第 1788 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1788`

### `pruneEmptyCards`（js-function）— 源码第 1852 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1852`

### `expandFolds`（js-function）— 源码第 1859 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1859`

### `headHtml`（js-function）— 源码第 1863 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1863`

### `mountGraphs`（js-function）— 源码第 1877 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1877`

### `groupSections`（js-function）— 源码第 1893 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1893`

### `composeBody`（js-function）— 源码第 1906 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1906`

### `renderView`（js-function）— 源码第 1917 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1917`

### `acts`（js-function）— 源码第 139 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:139`

### `badge`（js-function）— 源码第 140 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:140`

### `metaVal`（js-function）— 源码第 145 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:145`

### `meta`（js-function）— 源码第 150 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:150`

### `pav`（js-function）— 源码第 162 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:162`

### `value`（js-function）— 源码第 200 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:200`

### `me`（js-function）— 源码第 280 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:280`

### `hit`（js-function）— 源码第 285 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:285`

### `only`（js-function）— 源码第 289 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:289`

### `startOfDay`（js-function）— 源码第 428 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:428`

### `md`（js-function）— 源码第 432 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:432`

### `fn`（js-function）— 源码第 498 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:498`

### `res`（js-function）— 源码第 539 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:539`

### `qs`（js-function）— 源码第 742 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:742`

### `toHtml`（js-function）— 源码第 810 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:810`

### `lastAt`（js-function）— 源码第 819 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:819`

### `daySep`（js-function）— 源码第 847 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:847`

### `flush`（js-function）— 源码第 852 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:852`

### `mc`（js-function）— 源码第 869 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:869`

### `resolveId`（js-function）— 源码第 875 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:875`

### `childOf`（js-function）— 源码第 886 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:886`

### `nextTxt`（js-function）— 源码第 923 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:923`

### `head`（js-function）— 源码第 962 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:962`

### `w`（js-function）— 源码第 971 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:971`

### `size`（js-function）— 源码第 977 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:977`

### `fail`（js-function）— 源码第 1030 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1030`

### `proj`（js-function）— 源码第 1110 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1110`

### `metaBits`（js-function）— 源码第 1117 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1117`

### `headMain`（js-function）— 源码第 1121 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1121`

### `draft`（js-function）— 源码第 1124 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1124`

### `summary`（js-function）— 源码第 1126 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1126`

### `push`（js-function）— 源码第 1163 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1163`

### `seg`（js-function）— 源码第 1179 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1179`

### `click`（js-function）— 源码第 1195 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1195`

### `here`（js-function）— 源码第 1215 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1215`

### `v`（js-function）— 源码第 1279 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1279`

### `inferParent`（js-function）— 源码第 1303 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1303`

### `parentOf`（js-function）— 源码第 1315 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1315`

### `depthOf`（js-function）— 源码第 1316 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1316`

### `nodeOf`（js-function）— 源码第 1354 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1354`

### `cols`（js-function）— 源码第 1361 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1361`

### `want`（js-function）— 源码第 1400 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1400`

### `node`（js-function）— 源码第 1409 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1409`

### `dfs`（js-function）— 源码第 1429 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1429`

### `when`（js-function）— 源码第 1470 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1470`

### `g`（js-function）— 源码第 1523 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1523`

### `rows`（js-function）— 源码第 1547 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1547`

### `chip`（js-function）— 源码第 1637 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1637`

### `view`（js-function）— 源码第 1638 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1638`

### `m`（js-function）— 源码第 1654 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1654`

### `inChips`（js-function）— 源码第 1661 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1661`

### `outChips`（js-function）— 源码第 1662 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1662`

### `inv`（js-function）— 源码第 1695 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1695`

### `gateOf`（js-function）— 源码第 1707 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1707`

### `fields`（js-function）— 源码第 1755 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1755`

### `marks`（js-function）— 源码第 1792 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1792`

### `deckRows`（js-function）— 源码第 1806 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1806`

### `deckId`（js-function）— 源码第 1808 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1808`

### `deckAside`（js-function）— 源码第 1809 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1809`

### `badges`（js-function）— 源码第 1865 行
- 职责: （无 docstring）
- 位置: `ai_new/modules/agent/web/data/console/render.js:1865`
