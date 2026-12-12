"""render.js 分栏回归：有 lane 区块时，没有 lane 的区块不能被丢掉。

跑法：CHROME=/usr/local/bin/chromium python3 scripts/test_render_lane.py
做法：把 render.js 原文注入一个空页面，直接调纯函数 groupSections / composeBody，
      断言 single 区块在三个边界（有 lane / 全无 lane / 全 lane）下都被保留且顺序稳定。
"""
from __future__ import annotations
import os
import sys

from playwright.async_api import async_playwright

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "ai_new", "modules", "agent", "web", "data", "console")
# 浏览器可执行文件：CHROME 环境变量优先（CI/容器里指到装好的 chromium），
# 没给就交给 playwright 自带浏览器。写死 /usr/local/bin/chromium 只在
# Linux 镜像里成立，Windows 上必然报 executable doesn't exist。
_CHROME = os.environ.get("CHROME", "").strip()
CHROME = _CHROME or None
FAILS = []


def check(name, ok, detail=""):
    print(("  OK  " if ok else "  FAIL") + " " + name + ((" · " + str(detail)) if detail and not ok else ""))
    if not ok:
        FAILS.append(name + (" · " + str(detail) if detail else ""))


def src(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


async def main():
    js = src("render.js")
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        pg = await b.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.set_content("<!doctype html><html><body></body></html>")
        await pg.add_script_tag(content=js)

        # 1) 混合：一个 left + 一个无 lane + 一个 right
        g = await pg.evaluate("() => groupSections([{lane:'left',k:'L'},{k:'S1'},{lane:'right',k:'R'},{k:'S2'}])")
        check("混合时无 lane 区块归 single", [i["sec"]["k"] for i in g["single"]] == ["S1", "S2"], g)
        check("lane 区块归位", [i["sec"]["k"] for i in g["left"]] == ["L"]
              and [i["sec"]["k"] for i in g["right"]] == ["R"], g)
        check("索引保留原序位", [i["i"] for i in g["single"]] == [1, 3], g)

        body = await pg.evaluate("""() => composeBody({
            single:['<p>S1</p>','<p>S2</p>'],
            left:['<p>L</p>'], right:['<p>R</p>']})""")
        check("拼装后 single 仍在", "<p>S1</p>" in body and "<p>S2</p>" in body, body[:120])
        check("拼装后三路都在", "<p>L</p>" in body and "<p>R</p>" in body, body[:120])
        check("single 排在双列之前", body.find("<p>S1</p>") < body.find("ticket-grid"), body[:120])

        # 2) 全无 lane：纯 single，不产生空网格
        body2 = await pg.evaluate("""() => {
            const g = groupSections([{k:'A'},{k:'B'}]);
            return composeBody({single: g.single.map((it) => '<p>' + it.sec.k + '</p>'), left: [], right: []});
        }""")
        check("全无 lane 不出现空网格", "ticket-grid" not in body2 and "<p>A</p>" in body2, body2[:120])

        # 3) 全 lane：单侧时 solo（另一列不占位）
        body3 = await pg.evaluate("""() => composeBody({single:[], left:['<p>L</p>'], right:[]})""")
        check("单侧有内容走 solo", "solo" in body3 and "lane-right" not in body3, body3[:160])

        # 4) 工具往返去重：检查点把同一轮消息重复落库时，只保留带结果的那一张卡。
        dup = await pg.evaluate("""() => {
            const base = [{role:'user', content:'开始'}];
            const run = [
              {role:'assistant', content:'', at:10, tool_calls:[
                {id:'call_1', function:{name:'artifact_write', arguments:'{"path":"docs/feature.md"}'}}]},
              {role:'tool', content:'{"ok":true,"result":{"text":"已落盘"}}', at:11, tool_call_id:'call_1'}
            ];
            return pairItems(base.concat(run, run)).filter((x) => x.kind === 'call').length;
        }""")
        check("重复工具往返只留一张卡", dup == 1, dup)

        # 5) 消息头像与群聊标题头像共用 member_chip 入口。
        av = await pg.evaluate("""() => {
            window.ROLE_COLORS = {};
            window.paletteOf = () => ['#123456'];
            window.esc = (x) => String(x == null ? '' : x);
            return msgAvatarHtml('tester', [{display:'tester', role:'tester'}]);
        }""")
        check("消息头像可点开成员卡", 'data-clk="member_chip"' in av and 'data-member="0"' in av, av)

        # 6) 真实页面不报错（秘书页/项目详情用到了 lane）
        check("注入 render.js 无 JS 异常", not errors, errors[:3])
        await b.close()
    if FAILS:
        print("render 分栏回归：%d 项失败" % len(FAILS))
        sys.exit(1)
    print("render 分栏回归：全部通过")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
