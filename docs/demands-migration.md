# 需求语义化迁移清单

一份 204 步的作业单。每条需求一行：读原文 → 读路由代码 → 把语义写回 yaml。

- 机器只做两件事：生成这张清单、最后跑校验。**语义不由机器生成**。
- 状态：`✅ 已迁移` / `⬜ 待迁移`。每一步完成前，`means` / `outcomes` / `gaps` 三块必须由人（模型）读完代码后写出。

进度：204 / 204

| # | 状态 | 需求 | 模块 | 步骤 | 触发 |
| --- | --- | --- | --- | --- | --- |
| 1 | ✅ | `view-arch` | (无路由) | 0 | view:arch |
| 2 | ✅ | `view-architecture` | (无路由) | 0 | view:architecture |
| 3 | ✅ | `view-artifacts` | (无路由) | 0 | view:artifacts |
| 4 | ✅ | `view-click-machine` | (无路由) | 0 | view:click-machine |
| 5 | ✅ | `view-cloud-info` | (无路由) | 0 | view:cloud-info |
| 6 | ✅ | `view-cloud` | (无路由) | 0 | view:cloud |
| 7 | ✅ | `view-code-doc` | (无路由) | 0 | view:code-doc |
| 8 | ✅ | `view-forms` | (无路由) | 0 | callable |
| 9 | ✅ | `view-knowledge-doc` | (无路由) | 0 | view:knowledge-doc |
| 10 | ✅ | `view-knowledge` | (无路由) | 0 | view:knowledge |
| 11 | ✅ | `view-logs` | (无路由) | 0 | view:logs |
| 12 | ✅ | `view-node-chat` | (无路由) | 0 | view:node-chat |
| 13 | ✅ | `view-nodes` | (无路由) | 0 | view:nodes |
| 14 | ✅ || `view-ops` | (无路由) | 0 | view:ops |
| 15 | ✅ | `view-position` | (无路由) | 0 | view:position |
| 16 | ✅ | `view-positions` | (无路由) | 0 | view:positions |
| 17 | ✅ | `view-project-detail` | (无路由) | 0 | view:project |
| 18 | ✅ | `view-projects-list` | (无路由) | 0 | view:projects |
| 19 | ✅ | `view-secretary-info` | (无路由) | 0 | view:secretary-info |
| 20 | ✅ | `view-secretary` | (无路由) | 0 | view:secretary |
| 21 | ✅ | `view-skill-chat` | (无路由) | 0 | view:skill-chat |
| 22 | ✅ | `view-skill-decompose` | (无路由) | 0 | view:skill-decompose |
| 23 | ✅ | `view-skills` | (无路由) | 0 | view:skills |
| 24 | ✅ | `view-ticket-thread` | (无路由) | 0 | view:ticket |
| 25 | ✅ | `view-tickets` | (无路由) | 0 | view:tickets |
| 26 | ✅ | `view-timer` | (无路由) | 0 | view:timers |
| 27 | ✅ | `view-tools` | (无路由) | 0 | view:tools |
| 28 | ✅ | `view-trace` | (无路由) | 0 | view:trace |
| 29 | ✅ | `view-traces` | (无路由) | 0 | view:traces |
| 30 | ✅ | `view-user` | (无路由) | 0 | view:user |
| 31 | ✅ | `knowledge-compose` | config | 3 | callable |
| 32 | ✅ | `knowledge-list` | config | 7 | callable |
| 33 | ✅ | `knowledge-read` | config | 9 | callable |
| 34 | ✅ | `knowledge-remove-project` | config | 5 | callable |
| 35 | ✅ | `knowledge-search` | config | 4 | callable |
| 36 | ✅ | `ops-logs` | config | 8 | callable |
| 37 | ✅ | `ops-overview` | config | 10 | callable |
| 38 | ✅ | `project-tree` | config | 4 | callable |
| 39 | ✅ | `react-run` | config | 7 | callable |
| 40 | ✅ || `role-session-open` | config | 15 | callable |
| 41 | ✅ | `runtime-params` | config | 1 | callable |
| 42 | ✅ || `session-resume` | config | 5 | callable |
| 43 | ✅ || `session-spawn` | config | 20 | callable |
| 44 | ✅ || `session-stuck-scan` | config | 5 | callable |
| 45 | ✅ | `ticket-list` | config | 3 | callable |
| 46 | ✅ | `ticket-split` | config | 5 | callable |
| 47 | ✅ | `ticket-stall-scan` | config | 6 | callable |
| 48 | ✅ | `timer-tick` | config | 5 | callable |
| 49 | ✅ | `todo-write` | config | 5 | callable |
| 50 | ✅ | `click-machine` | demand_engine | 1 | callable |
| 51 | ✅ | `code-docs-group` | demand_engine | 1 | callable |
| 52 | ✅ | `code-docs-read` | demand_engine | 1 | callable |
| 53 | ✅ | `code-docs` | demand_engine | 1 | callable |
| 54 | ✅ | `console-chrome` | demand_engine | 1 | callable |
| 55 | ✅ | `console-shell` | demand_engine | 1 | callable |
| 56 | ✅ | `demands-list` | demand_engine | 1 | callable |
| 57 | ✅ | `demands-manifest` | demand_engine | 1 | callable |
| 58 | ✅ | `ops-scan` | demand_engine | 1 | callable |
| 59 | ✅ | `secretary-autoflush` | demand_engine | 1 | on:secretary.queued |
| 60 | ✅ || `session-ask` | demand_engine | 3 | callable |
| 61 | ✅ || `session-state` | demand_engine | 2 | callable |
| 62 | ✅ | `ticket-file` | demand_engine | 3 | callable |
| 63 | ✅ | `ticket-files` | demand_engine | 4 | callable |
| 64 | ✅ | `ticket-role-task` | demand_engine | 6 | callable |
| 65 | ✅ | `view-spec` | demand_engine | 1 | callable |
| 66 | ✅ | `views-index` | demand_engine | 1 | callable |
| 67 | ✅ | `views-list` | demand_engine | 1 | callable |
| 68 | ✅ | `web-page` | demand_engine | 6 | callable |
| 69 | ✅ | `library-check` | library | 4 | callable |
| 70 | ✅ | `library-get` | library | 4 | callable |
| 71 | ✅ | `library-list` | library | 4 | callable |
| 72 | ✅ | `library-role-prompt` | library | 6 | callable |
| 73 | ✅ | `library-summary` | library | 4 | callable |
| 74 | ✅ | `position-get` | library | 7 | callable |
| 75 | ✅ | `position-list` | library | 4 | callable |
| 76 | ✅ | `position-tools` | library | 4 | callable |
| 77 | ✅ | `project-positions` | library | 9 | callable |
| 78 | ✅ | `project-skills` | library | 8 | callable |
| 79 | ✅ | `project-tools` | library | 8 | callable |
| 80 | ✅ || `role-session-members` | library | 4 | callable |
| 81 | ✅ || `session-machine` | library | 9 | callable |
| 82 | ✅ | `skill-uninstall` | library | 9 | callable |
| 83 | ✅ | `skills-list` | library | 4 | callable |
| 84 | ✅ | `tools-deps` | library | 4 | callable |
| 85 | ✅ | `tools-install` | library | 4 | callable |
| 86 | ✅ | `deploy-topology` | nodes | 1 | callable |
| 87 | ✅ | `node-bind` | nodes | 2 | callable |
| 88 | ✅ | `node-configure` | nodes | 2 | callable |
| 89 | ✅ | `nodes-acquire` | nodes | 1 | callable |
| 90 | ✅ | `nodes-backups` | nodes | 1 | callable |
| 91 | ✅ | `nodes-entry` | nodes | 1 | callable |
| 92 | ✅ | `nodes-fence-check` | nodes | 1 | callable |
| 93 | ✅ | `nodes-heartbeat` | nodes | 1 | callable |
| 94 | ✅ | `nodes-list` | nodes | 1 | callable |
| 95 | ✅ | `nodes-migrations` | nodes | 1 | callable |
| 96 | ✅ | `nodes-project-node` | nodes | 1 | callable |
| 97 | ✅ | `nodes-push-register` | nodes | 2 | callable |
| 98 | ✅ | `nodes-reassign` | nodes | 1 | callable |
| 99 | ✅ | `nodes-register` | nodes | 1 | callable |
| 100 | ✅ | `nodes-release` | nodes | 1 | callable |
| 101 | ✅ | `nodes-renew` | nodes | 1 | callable |
| 102 | ✅ | `nodes-role` | nodes | 1 | callable |
| 103 | ✅ || `role-session-message` | runtime | 2 | callable |
| 104 | ✅ | `secretary-discard` | runtime | 2 | callable |
| 105 | ✅ | `secretary-flush` | runtime | 3 | callable |
| 106 | ✅ | `secretary-intake` | runtime | 4 | callable |
| 107 | ✅ || `session-draft` | runtime | 1 | callable |
| 108 | ✅ | `ticket-close` | runtime | 2 | callable |
| 109 | ✅ | `ticket-create-audit` | runtime | 2 | callable |
| 110 | ✅ | `ticket-create` | runtime | 3 | callable |
| 111 | ✅ | `ticket-freeze` | runtime | 2 | callable |
| 112 | ✅ | `ticket-message` | runtime | 2 | callable |
| 113 | ✅ | `ticket-note` | runtime | 2 | callable |
| 114 | ✅ | `ticket-unfreeze` | runtime | 2 | callable |
| 115 | ✅ | `timer-create` | runtime | 2 | callable |
| 116 | ✅ | `timer-delete` | runtime | 2 | callable |
| 117 | ✅ | `timer-toggle` | runtime | 2 | callable |
| 118 | ✅ | `timer-update` | runtime | 2 | callable |
| 119 | ✅ | `decompose-install` | clock | 5 | callable |
| 120 | ✅ | `health-live` | clock | 2 | callable |
| 121 | ✅ | `health-self` | clock | 8 | callable |
| 122 | ✅ | `library-design` | clock | 9 | callable |
| 123 | ✅ | `library-prompt-patch` | clock | 8 | callable |
| 124 | ✅ | `ops-export` | clock | 3 | callable |
| 125 | ✅ | `ops-record` | clock | 9 | callable |
| 126 | ✅ || `session-destroy` | clock | 8 | callable |
| 127 | ✅ || `session-finished` | clock | 27 | on:sessions.finished |
| 128 | ✅ || `session-run` | clock | 53 | callable |
| 129 | ✅ || `session-send` | clock | 8 | callable |
| 130 | ✅ | `skill-disable` | clock | 6 | callable |
| 131 | ✅ | `skill-enable` | clock | 6 | callable |
| 132 | ✅ || `ticket-role-spawn` | clock | 8 | callable |
| 133 | ✅ | `cloud-audit-list` | cloud | 1 | callable |
| 134 | ✅ | `cloud-configure` | cloud | 4 | callable |
| 135 | ✅ | `cloud-connection-test` | cloud | 1 | callable |
| 136 | ✅ | `cloud-probe-roundtrip` | cloud | 1 | callable |
| 137 | ✅ | `cloud-profile-delete` | cloud | 2 | callable |
| 138 | ✅ | `cloud-profile-get` | cloud | 1 | callable |
| 139 | ✅ | `cloud-profile-list` | cloud | 1 | callable |
| 140 | ✅ | `cloud-profile-save` | cloud | 2 | callable |
| 141 | ✅ | `cloud-profile-switch` | cloud | 2 | callable |
| 142 | ✅ | `cloud-project-status` | cloud | 1 | callable |
| 143 | ✅ | `cloud-provider-list` | cloud | 1 | callable |
| 144 | ✅ | `cloud-status` | cloud | 1 | callable |
| 145 | ✅ | `cloud-sync-plan` | cloud | 1 | callable |
| 146 | ✅ | `cloud-sync-run` | cloud | 2 | callable |
| 147 | ✅ | `project-override-toggle` | projects | 2 | callable |
| 148 | ✅ | `project-workspace` | projects | 1 | callable |
| 149 | ✅ | `projects-archive` | projects | 2 | callable |
| 150 | ✅ | `projects-create` | projects | 2 | callable |
| 151 | ✅ | `projects-delete` | projects | 2 | callable |
| 152 | ✅ | `projects-get` | projects | 4 | callable |
| 153 | ✅ | `projects-list` | projects | 2 | callable |
| 154 | ✅ | `projects-rename` | projects | 2 | callable |
| 155 | ✅ | `projects-set-root` | projects | 2 | callable |
| 156 | ✅ || `ticket-thread` | projects | 11 | callable |
| 157 | ✅ | `artifacts-index` | artifacts | 3 | callable |
| 158 | ✅ | `artifacts-list` | artifacts | 6 | callable |
| 159 | ✅ | `artifacts-read` | artifacts | 10 | callable |
| 160 | ✅ | `artifacts-stats` | artifacts | 2 | callable |
| 161 | ✅ | `artifacts-write` | artifacts | 2 | callable |
| 162 | ✅ | `channel-list` | channel | 2 | callable |
| 163 | ✅ | `channel-post` | channel | 2 | callable |
| 164 | ✅ | `channel-since` | channel | 1 | callable |
| 165 | ✅ | `channel-tail` | channel | 3 | callable |
| 166 | ✅ | `web-chat-reply` | channel | 2 | on:channel.posted |
| 167 | ✅ | `auth-change-password` | auth | 1 | callable |
| 168 | ✅ | `auth-login` | auth | 2 | callable |
| 169 | ✅ | `auth-logout` | auth | 2 | callable |
| 170 | ✅ | `auth-status` | auth | 1 | callable |
| 171 | ✅ | `decompose-deps` | decompose | 2 | callable |
| 172 | ✅ | `decompose-index` | decompose | 1 | callable |
| 173 | ✅ | `decompose-inspect` | decompose | 2 | callable |
| 174 | ✅ | `decompose-register` | decompose | 4 | callable |
| 175 | ✅ | `message-wire` | sessions | 4 | callable |
| 176 | ✅ || `session-get` | sessions | 5 | callable |
| 177 | ✅ || `session-list` | sessions | 2 | callable |
| 178 | ✅ || `session-wait` | sessions | 3 | callable |
| 179 | ✅ | `archive-gc` | archive | 3 | callable |
| 180 | ✅ | `archive-observability` | archive | 1 | callable |
| 181 | ✅ | `archive-transparent-read` | archive | 2 | callable |
| 182 | ✅ | `knowledge-index` | knowledge | 4 | callable |
| 183 | ✅ | `knowledge-overview` | knowledge | 2 | callable |
| 184 | ✅ | `knowledge-write` | knowledge | 2 | callable |
| 185 | ✅ | `ticket-get` | store | 4 | callable |
| 186 | ✅ | `ticket-roles` | store | 3 | callable |
| 187 | ✅ | `tools-list` | store | 2 | callable |
| 188 | ✅ | `trace-get` | trace | 1 | callable |
| 189 | ✅ | `trace-list` | trace | 1 | callable |
| 190 | ✅ | `trace-slow` | trace | 1 | callable |
| 191 | ✅ | `llm-chat-stream` | llm | 1 | callable |
| 192 | ✅ | `llm-chat` | llm | 1 | callable |
| 193 | ✅ | `sandbox-capability` | sandbox | 1 | callable |
| 194 | ✅ | `sandbox-plan` | sandbox | 1 | callable |
| 195 | ✅ | `secretary-index` | secretary | 1 | callable |
| 196 | ✅ | `secretary-timers` | secretary | 1 | callable |
| 197 | ✅ | `timer-index` | timer | 1 | callable |
| 198 | ✅ | `timer-list` | timer | 1 | callable |
| 199 | ✅ | `api-snapshot` | api | 1 | callable |
| 200 | ✅ | `asr-transcribe` | asr | 2 | callable |
| 201 | ✅ | `logs-index` | logs | 3 | callable |
| 202 | ✅ | `api-notify` | send:api | 1 | callable |
| 203 | ✅ | `todo-context` | todos | 1 | callable |
| 204 | ✅ | `tool-external-run` | tools | 1 | callable |

## 批次

按模块成批推进，一批读透一个模块的代码，改完再下一批。

1. **(无路由)**（30 条待改）：`view-arch`、`view-architecture`、`view-artifacts`、`view-click-machine`、`view-cloud-info`、`view-cloud`、`view-code-doc`、`view-forms`、`view-knowledge-doc`、`view-knowledge`、`view-logs`、`view-node-chat`、`view-nodes`、`view-ops`、`view-position`、`view-positions`、`view-project-detail`、`view-projects-list`、`view-secretary-info`、`view-secretary`、`view-skill-chat`、`view-skill-decompose`、`view-skills`、`view-ticket-thread`、`view-tickets`、`view-timer`、`view-tools`、`view-trace`、`view-traces`、`view-user`
2. **config**（19 条待改）：`knowledge-compose`、`knowledge-list`、`knowledge-read`、`knowledge-remove-project`、`knowledge-search`、`ops-logs`、`ops-overview`、`project-tree`、`react-run`、`role-session-open`、`runtime-params`、`session-resume`、`session-spawn`、`session-stuck-scan`、`ticket-list`、`ticket-split`、`ticket-stall-scan`、`timer-tick`、`todo-write`
3. **demand_engine**（16 条待改）：`click-machine`、`code-docs-group`、`code-docs-read`、`code-docs`、`console-chrome`、`console-shell`、`ops-scan`、`secretary-autoflush`、`session-ask`、`session-state`、`ticket-file`、`ticket-files`、`ticket-role-task`、`view-spec`、`views-index`、`web-page`
4. **library**（17 条待改）：`library-check`、`library-get`、`library-list`、`library-role-prompt`、`library-summary`、`position-get`、`position-list`、`position-tools`、`project-positions`、`project-skills`、`project-tools`、`role-session-members`、`session-machine`、`skill-uninstall`、`skills-list`、`tools-deps`、`tools-install`
5. **nodes**（17 条待改）：`deploy-topology`、`node-bind`、`node-configure`、`nodes-acquire`、`nodes-backups`、`nodes-entry`、`nodes-fence-check`、`nodes-heartbeat`、`nodes-list`、`nodes-migrations`、`nodes-project-node`、`nodes-push-register`、`nodes-reassign`、`nodes-register`、`nodes-release`、`nodes-renew`、`nodes-role`
6. **runtime**（16 条待改）：`role-session-message`、`secretary-discard`、`secretary-flush`、`secretary-intake`、`session-draft`、`ticket-close`、`ticket-create-audit`、`ticket-create`、`ticket-freeze`、`ticket-message`、`ticket-note`、`ticket-unfreeze`、`timer-create`、`timer-delete`、`timer-toggle`、`timer-update`
7. **clock**（14 条待改）：`decompose-install`、`health-live`、`health-self`、`library-design`、`library-prompt-patch`、`ops-export`、`ops-record`、`session-destroy`、`session-finished`、`session-run`、`session-send`、`skill-disable`、`skill-enable`、`ticket-role-spawn`
8. **cloud**（14 条待改）：`cloud-audit-list`、`cloud-configure`、`cloud-connection-test`、`cloud-probe-roundtrip`、`cloud-profile-delete`、`cloud-profile-get`、`cloud-profile-list`、`cloud-profile-save`、`cloud-profile-switch`、`cloud-project-status`、`cloud-provider-list`、`cloud-status`、`cloud-sync-plan`、`cloud-sync-run`
9. **projects**（10 条待改）：`project-override-toggle`、`project-workspace`、`projects-archive`、`projects-create`、`projects-delete`、`projects-get`、`projects-list`、`projects-rename`、`projects-set-root`、`ticket-thread`
10. **artifacts**（5 条待改）：`artifacts-index`、`artifacts-list`、`artifacts-read`、`artifacts-stats`、`artifacts-write`
11. ~~**channel**（5 条待改）~~ 已全部迁移并答题：`channel-list`、`channel-post`、`channel-since`、`channel-tail`、`web-chat-reply`
12. **auth**（4 条待改）：`auth-change-password`、`auth-login`、`auth-logout`、`auth-status`
13. **decompose**（4 条待改）：`decompose-deps`、`decompose-index`、`decompose-inspect`、`decompose-register`
14. **sessions**（4 条待改）：`message-wire`、`session-get`、`session-list`、`session-wait`
15. **archive**（2 条待改）：`archive-observability`、`archive-transparent-read`
16. **knowledge**（3 条待改）：`knowledge-index`、`knowledge-overview`、`knowledge-write`
17. **store**（3 条待改）：`ticket-get`、`ticket-roles`、`tools-list`
18. **trace**（3 条待改）：`trace-get`、`trace-list`、`trace-slow`
19. **llm**（2 条待改）：`llm-chat-stream`、`llm-chat`
20. **sandbox**（2 条待改）：`sandbox-capability`、`sandbox-plan`
21. **secretary**（2 条待改）：`secretary-index`、`secretary-timers`
22. **timer**（2 条待改）：`timer-index`、`timer-list`
24. **asr**（1 条待改）：`asr-transcribe`
25. **logs**（1 条待改）：`logs-index`
26. **send:api**（1 条待改）：`api-notify`
27. **todos**（1 条待改）：`todo-context`
28. **tools**（1 条待改）：`tool-external-run`
