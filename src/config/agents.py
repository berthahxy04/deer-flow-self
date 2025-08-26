# Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

from typing import Literal

# Define available LLM types
LLMType = Literal["basic", "reasoning", "vision", "code"]

# Define agent-LLM mapping
AGENT_LLM_MAP: dict[str, LLMType] = {
    "coordinator": "reasoning",  # 使用深度思考模型进行用户交互和任务协调
    "planner": "reasoning",     # 使用深度思考模型进行计划制定
    "researcher": "reasoning",  # 使用深度思考模型进行研究分析
    "coder": "basic",          # 代码任务使用基础模型即可
    "reporter": "reasoning",    # 使用深度思考模型进行报告撰写
    "podcast_script_writer": "basic",
    "ppt_composer": "basic",
    "prose_writer": "basic",
    "prompt_enhancer": "basic",
}
