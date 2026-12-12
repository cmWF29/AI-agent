# DEPRECATED: d10 收编归档副本（原始文件保留在 E:\AI\apply_d8_d9_text.py，未删除）。
# 说明：本脚本为一次性历史治理脚本，仅供追溯，不再维护。
# 替代品：仅供追溯，不再维护

"""cloud-profile-save 正文落地 D8 + D9（规则性批量改写，用脚本执行）。

D8：把「本次不落盘、不写审计」改成「本次不落 profiles 配置与凭证，审计按平台语义新增一条 deny 记录」，
    来源标「原句『被拒并留痕』+ 平台约定」。
D9：
  - 接口契约类 → how.io / how.storage 补写（company 必填 trim、categories 枚举白名单、
    credential_ref、created/updated、state_dir、policy 六键必填）。
  - 状态变更类 → what.observable 补写「首套自动置 active」。
"""
import io
import sys
from pathlib import Path

YAML = Path(r"E:\AI\hive-ai\ai_new\modules\agent_common\demand_engine\data\demands"
            r"\cloud-profile-save.yaml")
SRC = "平台约定 平台既有约定：ApiError + 业务 code + 4xx"
SRC2 = "原句「被拒并留痕」+ 平台约定 平台既有约定：ApiError + 业务 code + 4xx"

REPL = [
    # D8 —— what 段三处 + how.errors 一处
    ("→ HTTP 400，本次不落盘、不写审计'",
     "→ HTTP 400，本次不落 profiles 配置与凭证，审计按平台语义新增一条 deny 记录'"),
    ("→ HTTP 400，不得保存或更新云端 profile，本次不落盘、不写审计'",
     "→ HTTP 400，不得保存或更新云端 profile：本次不落 profiles 配置与凭证，"
     "审计按平台语义新增一条 deny 记录'"),
    ("→ HTTP 400，整次保存被拒，本次不落盘、不写审计'",
     "→ HTTP 400，整次保存被拒：本次不落 profiles 配置与凭证，"
     "审计按平台语义新增一条 deny 记录'"),
    ("profiles.yaml 无该 profile 新增或更新、审计台账无新增行、凭证不落盘'",
     "profiles.yaml 无该 profile 新增或更新、凭证不落盘、"
     "审计台账按平台语义新增一条 deny 记录'"),
    ("该 profile 未出现在 profiles.yaml 清单、审计台账无新增行、凭证不落盘'",
     "该 profile 未出现在 profiles.yaml 清单、凭证不落盘、"
     "审计台账按平台语义新增一条 deny 记录'"),
]

OBS_ANCHOR = "  forbidden: # 来源: 原句「公共级岗位/管理员保存或更新一套云端 profile；端点做协议/白名单/穿越校验，凭证密封后落盘，配置变更写审计台账」\n"
OBS_ADD = ("  - '首套 profile 保存成功后，若运行状态里还没有生效 profile，则把该 profile 的 id 记为生效 profile；"
           "此后 cloud.status 的生效 profile 与 cloud.profile_switch 的切换基线都以它为准。'"
           " # 来源: 原句「公共级岗位/管理员保存或更新一套云端 profile」\n")

IO_ANCHOR = "  io: # 来源: 原句「公共级岗位/管理员保存或更新一套云端 profile；端点做协议/白名单/穿越校验，凭证密封后落盘，配置变更写审计台账」\n"
IO_ADD = (
    "  - '输入契约：company 必填，去首尾空白后不得为空，否则返回 bad_company/400；"
    "写入 profiles 的是去空白后的值。' # 来源: 平台约定 平台既有约定：ApiError + 业务 code + 4xx\n"
    "  - '输入契约：categories 必须为非空列表，每项须属于 CATEGORY_SOURCES"
    "（artifact/knowledge/log/session/ticket/trace）；空或非列表返回 bad_categories/400，"
    "未知项返回 unknown_category/400。' # 来源: 平台约定 平台既有约定：ApiError + 业务 code + 4xx\n"
    "  - '输入契约：provider 必须属于 PROVIDER_KINDS"
    "（s3/webdav/http_dir/wiki/rsync/fake/stub），否则返回 bad_provider/400。'"
    " # 来源: 平台约定 平台既有约定：ApiError + 业务 code + 4xx\n"
    "  - '输入契约：policy 六个键必须由调用方显式给全 —— interval_s/max_attempts/backoff_base_s/"
    "backoff_cap_s 为非负整数，conflict_policy 取 record/skip/overwrite，max_body_bytes 为非负整数；"
    "缺键、类型不符或负数返回 bad_policy/400，枚举越界返回 bad_conflict_policy/400，代码不做兜底默认。'"
    " # 来源: 平台约定 平台既有约定：ApiError + 业务 code + 4xx\n"
    "  - '输入契约：credential_ref 为可选字符串，缺省写空串；原样写入 profile，并在脱敏视图里对外可见。'"
    " # 来源: 平台约定 平台既有约定：ApiError + 业务 code + 4xx\n"
    "  - '时间字段：新建时 created 与 updated 都写 clock.now 的时戳；更新时保留原 created、只覆盖 updated；"
    "两个字段都随 profile 落盘并在脱敏视图里对外可见。' # 来源: 平台约定 平台既有约定：ApiError + 业务 code + 4xx\n"
)

STORE_ANCHOR = "  storage: # 来源: 原句「凭证密封后落盘，配置变更写审计台账」\n"
STORE_ADD = (
    "  - 'state_dir 由 profile id 构造为 cloud/profiles/<id>，不含公司名：不同公司下的同名 profile "
    "不共享状态目录；该字段随 profile 落盘并在脱敏视图里对外可见。'"
    " # 来源: 平台约定 平台既有约定：ApiError + 业务 code + 4xx\n"
)


def main():
    text = io.open(YAML, encoding="utf-8").read()
    n = 0
    for old, new in REPL:
        c = text.count(old)
        text = text.replace(old, new)
        n += c
        print("%-3d  %s" % (c, old[:34]))
    # 来源标注：只把「改写过的那几条」（行内含『不落 profiles』）的来源换成「原句『被拒并留痕』+ 平台约定」
    lines = []
    for line in text.splitlines(keepends=True):
        if "不落 profiles" in line and SRC in line:
            line = line.replace(SRC, SRC2)
        lines.append(line)
    text = "".join(lines)
    for anchor, add in ((OBS_ANCHOR, OBS_ADD), (IO_ANCHOR, IO_ADD), (STORE_ANCHOR, STORE_ADD)):
        assert anchor in text, anchor[:40]
        text = text.replace(anchor, anchor + add, 1)
    io.open(YAML, "w", encoding="utf-8", newline="\n").write(text)
    print("replaced=%d  inserted=3 组" % n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
