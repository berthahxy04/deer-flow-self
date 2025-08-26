"""测试URL保留功能的单元测试"""
import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock
from src.graph.nodes import _execute_agent_step
from src.graph.types import State
from src.prompts.planner_model import Plan, Step, StepType


@pytest.mark.asyncio
async def test_execute_agent_step_captures_tool_results():
    """测试_execute_agent_step函数是否能捕获工具调用结果"""
    
    # 创建模拟的代理
    mock_agent = AsyncMock()
    
    # 模拟工具消息（包含URL信息）
    mock_tool_message = MagicMock()
    mock_tool_message.type = 'tool'
    mock_tool_message.content = '''[
        {
            "title": "固态电池技术突破",
            "content": "固态电池技术在2024年取得重大突破...",
            "url": "https://example.com/solid-state-battery-1"
        },
        {
            "title": "电池市场分析", 
            "content": "全球电池市场预计将在未来五年内...",
            "url": "https://example.com/battery-market-analysis"
        }
    ]'''
    
    # 模拟AI响应消息
    mock_ai_message = MagicMock()
    mock_ai_message.content = "基于搜索结果，我发现了关于固态电池技术的重要信息。这项技术在能量密度和安全性方面都有显著提升。"
    
    # 设置代理返回的消息序列
    mock_agent.ainvoke.return_value = {
        "messages": [mock_tool_message, mock_ai_message]
    }
    
    # 创建测试状态
    test_state = State(
        messages=[],
        observations=[],
        research_topic="固态电池技术的最新发展",
        current_plan=Plan(
            locale="zh-CN",
            has_enough_context=False,
            thought="需要收集固态电池技术的相关信息",
            title="固态电池技术调研计划",
            steps=[
                Step(
                    need_search=True,
                    title="背景调研",
                    description="收集固态电池技术的基础信息",
                    step_type=StepType.RESEARCH
                )
            ]
        ),
        final_report=""
    )
    
    # 执行测试
    result = await _execute_agent_step(
        state=test_state,
        agent=mock_agent,
        agent_name="researcher"
    )
    
    # 验证结果
    assert result is not None, "应该返回Command对象"
    assert "observations" in result.update, "结果应该包含observations更新"
    
    observations = result.update["observations"]
    assert len(observations) > 0, "observations不应为空"
    
    # 检查observations中是否包含工具结果和URL
    observation_text = " ".join(observations)
    
    print(f"\n=== 测试结果 ===")
    print(f"Observations数量: {len(observations)}")
    print(f"\n=== Observations内容 ===")
    for i, obs in enumerate(observations):
        print(f"Observation {i+1}: {obs[:300]}...")
    
    # 验证工具结果被包含
    assert "Tool Result:" in observation_text, "应该包含工具结果标识"
    
    # 验证URL被保留
    url_count = observation_text.count("https://")
    assert url_count >= 2, f"应该至少包含2个URL，但只找到{url_count}个"
    assert "https://example.com/solid-state-battery-1" in observation_text, "应该包含第一个URL"
    assert "https://example.com/battery-market-analysis" in observation_text, "应该包含第二个URL"
    
    print(f"\n✅ 测试通过！找到{url_count}个URL")


if __name__ == "__main__":
    asyncio.run(test_execute_agent_step_captures_tool_results())