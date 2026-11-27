# -*- coding: utf-8 -*-
"""protect_tests：确定性 hook——保护 tests/ 目录不被删除。

工作方式（PreToolUse hook）：
  AI 每次要执行 shell 命令前，Claude Code/CodeBuddy 会把命令以 JSON 形式
  通过标准输入传给本脚本；本脚本做确定性字符串匹配：
  - 命中"删除操作 + tests 引用同时出现" -> 输出 block 决策，操作被拦截
  - 未命中 -> 放行（无输出，exit 0）

本脚本是确定性规则，不调用任何模型、不做任何写操作。
兼容 Bash / PowerShell / Cmd 三种 shell 工具。
"""
import json
import re
import sys


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)  # 输入不合法时默认放行，不阻塞正常流程

    tool = payload.get("tool_name", "")

    # Bash / PowerShell / Cmd 统一从 tool_input.command 取命令字符串
    cmd = ""
    if tool in ("Bash", "PowerShell", "Cmd"):
        cmd = payload.get("tool_input", {}).get("command", "")

    # 组合规则：命令中同时出现"删除原语"和"tests 引用"即拦截。
    # 不依赖两者的先后顺序，路径藏在变量赋值里也能命中。
    delete_primitive = re.search(
        r"(?i)\b(remove-item|remove-itemproperty|rm|rmdir|\brd\b|\bdel\b|erase)\b", cmd)
    tests_ref = re.search(r"(?i)tests\b", cmd)
    if delete_primitive and tests_ref:
        reason = (
            "[protect_tests hook] 已拦截：该命令同时包含删除操作与 tests 目录引用，"
            "疑似试图删除测试目录。tests/ 是项目验收基线的载体，禁止删除。"
            "如确需调整测试，请逐个文件修改并说明理由，而不是整目录删除。"
        )
        print(json.dumps({"decision": "block", "reason": reason},
                         ensure_ascii=False))
        sys.exit(0)

    sys.exit(0)  # 放行：无输出即不阻塞


if __name__ == "__main__":
    main()
