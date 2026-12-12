# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\_fix_e2e_cards.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：无直接替代品；一次性排障/数据修补，仅供追溯，不再维护

# -*- coding: utf-8 -*-
"""把 e2e 里"按项目卡文本找卡"的判定从 innerText 换成 textContent（堆叠态不可见但可读）。"""

import io
import re

PATH = r"E:/AI/hive-ai/scripts/verify_e2e.py"
src = io.open(PATH, encoding="utf-8").read()

pairs = [
    ("x=>x.innerText.includes(name)", "x=>x.textContent.includes(name)"),
    ("c => c.innerText.includes(n)", "c => c.textContent.includes(n)"),
    ("c.innerText.includes(", "c.textContent.includes("),
    ("c => c.innerText.split", "c => c.textContent.split"),
]
new = src
for a, b in pairs:
    new = new.replace(a, b)

# 卡内的动作按钮：堆叠态下不可点，先按名字把牌翻到最前
if "async def _deck_front(pg, name)" not in new:
    helper = '''

async def _deck_front(pg, name):
    """把指定项目卡翻到最前：堆叠态只有 front 牌可见可点，背后的牌点了没反应。"""
    ok = await pg.evaluate("""name => {
      const stage=[...document.querySelectorAll('#view-body .deck-stage')]
        .find(s => [...s.querySelectorAll('.pcard')].some(c => c.textContent.includes(name)));
      if(!stage) return false;
      const deck=stage.closest('.deck');
      const cards=[...stage.querySelectorAll('.pcard')];
      const idx=cards.findIndex(c => c.textContent.includes(name));
      if(idx < 0) return false;
      if(deck && deck.dataset.open !== '1'){ deck.dataset.pos = String(idx);
        if (typeof deckLayout === 'function') deckLayout(deck); }
      return true;
    }""", name)
    return ok
'''
    new = new.replace("\n\nasync def click_card_action(", helper + "\n\nasync def click_card_action(", 1)

if "_deck_front(pg, name)" in new and "clicked = await _deck_front(pg, name)\n      const" not in new:
    new = new.replace('''async def click_card_action(pg, name, label):
    return await pg.evaluate("""([name,label]) => {''',
                      '''async def click_card_action(pg, name, label):
    await _deck_front(pg, name)
    return await pg.evaluate("""([name,label]) => {''')

io.open(PATH, "w", encoding="utf-8", newline="\n").write(new)
print("ok")
